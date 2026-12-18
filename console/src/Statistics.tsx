import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { getJson, type DocumentSummary } from "./api";
import "./playground.css";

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
  return (
    <main className="container playground">
      <header className="archive-heading">
        <h1>Statistics</h1>
        {data && (
          <p>
            {Object.values(data.by_status)
              .reduce((a, b) => a + b, 0)
              .toLocaleString()}{" "}
            documents in the collection
          </p>
        )}
      </header>
      {isError ? (
        <button className="control" onClick={() => refetch()}>
          Retry loading statistics
        </button>
      ) : !data ? (
        <p role="status">Loading statistics…</p>
      ) : (
        <>
          <section className="synthesis">
            <h2>Recently added</h2>
            {data.recent.map((doc) => (
              <Link className="source-row" key={doc.id} to={"/reader?document=" + doc.id}>
                {doc.title}
              </Link>
            ))}
          </section>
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
