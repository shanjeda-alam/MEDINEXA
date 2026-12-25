"use client";

import { useEffect, useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Loading, Pager } from "@/components/admin/ui";
import { useI18n } from "@/i18n/I18nProvider";
import { apiBlob } from "@/lib/api";

/** Shows a document page by page, as pictures. The picture leaves memory when the viewer closes. */
export default function Viewer({ path, pages, title }) {
  const { t, te } = useI18n();
  const [page, setPage] = useState(1);
  const [state, setState] = useState({ page: 0, url: "", error: "" });
  useEffect(() => {
    let active = true;
    let url = "";
    apiBlob(`${path}/pages/${page}`)
      .then((blob) => {
        if (!active) return;
        url = URL.createObjectURL(blob);
        setState({ page, url, error: "" });
      })
      .catch((err) => active && setState({ page, url: "", error: err.message }));
    return () => {
      active = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [path, page]);
  return (
    <div className="mt-4 rounded-2xl bg-[#F8F7F4] p-3">
      {state.page !== page && <Loading />}
      {state.page === page && <Notice>{te(state.error)}</Notice>}
      {/* A private picture from memory: the image optimizer must never see it. */}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {state.page === page && state.url && <img src={state.url} alt={t("Page {0} of the document {1}", page, title || "")} className="mx-auto max-h-[80vh] w-auto max-w-full rounded-xl bg-white" />}
      <Pager page={page} totalPages={pages} onChange={setPage} />
    </div>
  );
}
