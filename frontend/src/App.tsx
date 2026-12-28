import { useState } from "react";
import { EntryPortal } from "@/components/EntryPortal";

function App() {
  const [entered, setEntered] = useState(false);

  if (!entered) {
    return <EntryPortal onEnter={() => setEntered(true)} />;
  }

  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-[#0a0a0c] px-6 text-zinc-100">
      <p className="font-mono text-xs tracking-[0.24em] text-zinc-400 uppercase">CINEMATCH STUDIO</p>
      <h1 className="mt-3 font-serif text-4xl">Movie Recommender Ready</h1>
    </main>
  );
}

export default App;
