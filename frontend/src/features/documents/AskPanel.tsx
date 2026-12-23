// A question, an answer, and for each statement the passage it comes from.
import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, type ChatMessage, type Conversation, type ConversationDetail } from "../../api/client";
import { Button, Card, ErrorBox, Field, Input, Select } from "../../components/ui";
import { currentLanguage } from "../../i18n";
import { openDocument } from "./DocumentsTab";

function Answer({ message, projectId }: { message: ChatMessage; projectId: string }) {
  const { t } = useTranslation();
  const number = new Map(message.citations.map((c, i) => [c.id, i + 1]));
  const open = useMutation({ mutationFn: (c: ChatMessage["citations"][number]) => openDocument(projectId, c.document_id, c.document, c.page) });
  return (
    <article className="space-y-3 rounded-lg bg-muted/50 p-4">
      <h3 className="font-medium"><bdi>{message.question}</bdi></h3>
      {message.outcome === "not_found" && <p className="text-sm">{t("docs.notFound")}</p>}
      {message.outcome === "passages" && <p className="text-sm">{t("docs.passages")}</p>}
      {message.segments.length > 0 && (
        <p dir="auto" className="whitespace-pre-line leading-relaxed">
          {message.segments.map((s, i) => <span key={i}>{s.text}{s.cites.map((c) => <a key={c} href={`#${message.id}-${c}`} aria-label={t("docs.source", { n: number.get(c) })} className="ms-1 rounded bg-accent px-1.5 text-xs font-medium text-accent-foreground">{number.get(c)}</a>)}</span>)}
        </p>
      )}
      {message.dropped > 0 && <p className="text-xs text-muted-foreground">{t("docs.dropped", { count: message.dropped })}</p>}
      {message.citations.length > 0 && (
        <ol className="space-y-2 text-sm" aria-label={t("docs.sources")}>
          {message.citations.map((c, i) => (
            <li key={c.id} id={`${message.id}-${c.id}`} className="scroll-mt-20 rounded-md border bg-card p-3 target:border-primary">
              <button type="button" className="text-start font-medium text-primary hover:underline" onClick={() => open.mutate(c)}>{i + 1}. <bdi>{c.document}</bdi>{c.unit && `, ${c.label || t(`docUnit.${c.unit}`, { n: c.page })}`}</button>
              <p dir="auto" className="mt-1 line-clamp-4 whitespace-pre-line text-muted-foreground">{c.text}</p>
            </li>
          ))}
        </ol>
      )}
      <ErrorBox error={open.error} />
    </article>
  );
}

export default function AskPanel({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const base = `/api/projects/${projectId}`;
  const [talkId, setTalkId] = useState<string>();
  const [question, setQuestion] = useState("");
  const list = useQuery({ queryKey: ["conversations", projectId], queryFn: () => api.get<Conversation[]>(`${base}/conversations`) });
  const talk = useQuery({ queryKey: ["conversation", talkId], enabled: !!talkId, queryFn: () => api.get<ConversationDetail>(`${base}/conversations/${talkId}`) });
  const ask = useMutation({
    mutationFn: () => api.post<ConversationDetail>(`${base}/ask`, { question, language: currentLanguage().code, conversation_id: talkId ?? null }),
    onSuccess: (c) => { qc.setQueryData(["conversation", c.id], c); setTalkId(c.id); setQuestion(""); void qc.invalidateQueries({ queryKey: ["conversations", projectId] }); },
  });
  const submit = (e: FormEvent) => { e.preventDefault(); ask.mutate(); };
  return (
    <Card title={t("docs.ask")} actions={talkId && <Button variant="secondary" onClick={() => setTalkId(undefined)}>{t("docs.new")}</Button>}>
      <div className="space-y-4">
        {!!list.data?.length && (
          <Field label={t("docs.history")}><Select value={talkId ?? ""} onChange={(e) => setTalkId(e.target.value || undefined)}><option value="">{t("docs.new")}</option>{list.data.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}</Select></Field>
        )}
        <div aria-live="polite" className="space-y-4">
          {talkId && talk.data?.messages.map((m) => <Answer key={m.id} message={m} projectId={projectId} />)}
          {ask.isPending && <p className="text-sm text-muted-foreground">{t("docs.thinking")}</p>}
        </div>
        <ErrorBox error={ask.error ?? talk.error ?? list.error} />
        <form onSubmit={submit} className="grid items-end gap-3 sm:grid-cols-[1fr_auto]">
          <Field label={t("docs.question")}><Input value={question} onChange={(e) => setQuestion(e.target.value)} minLength={3} maxLength={2000} required /></Field>
          <Button type="submit" disabled={ask.isPending}>{t("docs.send")}</Button>
        </form>
      </div>
    </Card>
  );
}
