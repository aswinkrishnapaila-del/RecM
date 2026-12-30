import { useEffect, useState } from "react";
import { EntryPortal, type BackendStatus } from "@/components/EntryPortal";
import { MovieHub } from "@/components/MovieHub";
import { fetchMovies, type Movie } from "@/lib/api";

function App() {
  const [entered, setEntered] = useState(false);
  const [featured, setFeatured] = useState<Movie[]>([]);
  const [backendStatus, setBackendStatus] = useState<BackendStatus>("waking");
  const [retryCount, setRetryCount] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    fetchMovies("", "", ctrl.signal)
      .then((rows) => {
        if (!ctrl.signal.aborted) {
          setFeatured(rows);
          setBackendStatus("ready");
        }
      })
      .catch((err) => {
        if (ctrl.signal.aborted || (err instanceof DOMException && err.name === "AbortError")) return;
        setBackendStatus("error");
      });
    return () => ctrl.abort();
  }, [retryCount]);

  if (!entered) {
    const stills = featured.slice(0, 4).map((m) => ({
      title: m.title.toUpperCase(),
      year: m.release_year,
      posterUrl: m.poster_url,
    }));
    return (
      <EntryPortal
        onEnter={() => setEntered(true)}
        stills={stills}
        backendStatus={backendStatus}
        onRetry={() => {
          setBackendStatus("waking");
          setRetryCount((c) => c + 1);
        }}
      />
    );
  }

  return <MovieHub initialMovies={featured} />;
}

export default App;
