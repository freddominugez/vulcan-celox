// Small layout decisions of the session Code screen, kept apart so they run in the test without a window.
import { icon } from "./dom.mjs";
import { t } from "./i18n.mjs";

/** Empty viewer after the folder opens: points to the tree only when the tree is on screen. */
export function pickHint(columnOpen) {
  if (columnOpen) return [t("Escolha um arquivo"), t("Clique num arquivo da árvore, ou use as setas e Enter."), ""];
  return [t("Escolha um arquivo"), t("Abra Arquivos para escolher um arquivo."),
    `<button type="button" class="btn btn-sm" data-sc="open-files">${icon("tree")}${t("Abrir Arquivos")}</button>`];
}
