import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { Command } from "cmdk";
import { Dialog } from "radix-ui";
import { FolderKanban, House, Plus } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { api, type Project } from "../api/client";

export default function CommandPalette({ open, setOpen }: { open: boolean; setOpen: (o: boolean) => void }) {
  const { t } = useTranslation();
  const nav = useNavigate();
  const projects = useQuery({ queryKey: ["projects"], enabled: open, queryFn: () => api.get<Project[]>("/api/projects") });

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setOpen(!open); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, setOpen]);

  const go = (path: string) => { setOpen(false); nav(path); };
  const item = "flex items-center gap-2.5 rounded-md px-3 py-2 text-sm data-[selected=true]:bg-accent data-[selected=true]:text-accent-foreground [&_svg]:size-4";

  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-black/50" />
        <Dialog.Content aria-describedby={undefined} className="fixed inset-x-4 top-[15vh] z-50 mx-auto max-w-lg overflow-hidden rounded-xl border bg-popover shadow-2xl">
          <Dialog.Title className="sr-only">{t("palette.title")}</Dialog.Title>
          <Command label={t("palette.title")}>
            <Command.Input placeholder={t("palette.placeholder")} className="w-full border-b bg-transparent px-4 py-3.5 text-sm outline-none placeholder:text-muted-foreground" />
            <Command.List className="max-h-80 overflow-y-auto p-2">
              <Command.Empty className="p-6 text-center text-sm text-muted-foreground">{t("palette.empty")}</Command.Empty>
              <Command.Item className={item} onSelect={() => go("/")}><House />{t("nav.home")}</Command.Item>
              <Command.Item className={item} onSelect={() => go("/projects")}><FolderKanban />{t("nav.projects")}</Command.Item>
              <Command.Item className={item} onSelect={() => go("/projects/new")}><Plus />{t("projects.new")}</Command.Item>
              {projects.data?.map((p) => (
                <Command.Item key={p.id} value={`${p.name} ${p.id}`} className={item} onSelect={() => go(`/projects/${p.id}`)}>
                  <FolderKanban />{p.name}
                </Command.Item>
              ))}
            </Command.List>
          </Command>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
