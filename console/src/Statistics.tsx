import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { getJson, type DocumentSummary } from "./api";
import "./playground.css";
import "./chat.css";

interface Stats {
  by_status: Record<string, number>;
  by_type: Record<string, number>;
  by_category: Record<string, number>;
  recent: DocumentSummary[];
}

export default function Statistics() {
  const { data, isError, refetch } = useQuery({
    queryKey: ["stats"],
    queryFn: ({ signal }) => getJson<Stats>("/v1/stats", signal),
  });
  const total = data && Object.values(data.by_status).reduce((a, b) => a + b, 0);
  return (
    <main className="container playground">
      <header className="archive-heading" data-scene="statistics">
        <h1>Library overview</h1>
        {total !== undefined && (
          <p>
            {total.toLocaleString()} {total === 1 ? "document" : "documents"} in the collection
          </p>
        )}
      </header>
      {isError ? (
        <button className="control" onClick={() => refetch()}>
          Retry loading statistics
        </button>
      ) : !data ? (
        <p role="status">Loading statistics…</p>
      ) : !total && !data.recent.length ? (
        <p role="status">The library has no documents yet. Check again after the next import.</p>
      ) : (
        <>
          {data.recent.length > 0 && (
            <section className="synthesis">
              <h2>Recently added</h2>
              {data.recent.map((doc) => (
                <Link className="source-row" key={doc.id} to={"/reader?document=" + doc.id}>
                  {doc.title}
                </Link>
              ))}
            </section>
          )}
          <div className="grid gap-5 md:grid-cols-3">
            {Object.entries({
              Status: data.by_status,
              Type: data.by_type,
              Category: data.by_category,
            }).map(([title, counts]) => (
              <section key={title} className="ranking">
                <h2>{title}</h2>
                <dl>
                  {Object.entries(counts)
                    .sort((a, b) => b[1] - a[1])
                    .map(([name, n]) => (
                      <div className="flex justify-between gap-3 py-1" key={name}>
                        <dt>{name}</dt>
                        <dd>{n.toLocaleString()}</dd>
                      </div>
                    ))}
                </dl>
              </section>
            ))}
          </div>
        </>
      )}
    </main>
  );
}
