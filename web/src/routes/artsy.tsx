import { createFileRoute, redirect } from "@tanstack/react-router";

// The artsy stack became the first taught word.
export const Route = createFileRoute("/artsy")({
  beforeLoad: () => {
    throw redirect({ to: "/words", search: { w: "artsy" } });
  },
});
