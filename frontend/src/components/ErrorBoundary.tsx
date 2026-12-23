import { Component, type ReactNode } from "react";
import i18n from "../i18n";
import { Button } from "./ui";

export default class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div role="alert" className="mx-auto max-w-md space-y-3 py-24 text-center">
        <h1 className="text-lg font-semibold">{i18n.t("error.title")}</h1>
        <p className="text-sm text-muted-foreground">{i18n.t("error.body")}</p>
        <Button onClick={() => window.location.reload()}>{i18n.t("error.reload")}</Button>
      </div>
    );
  }
}
