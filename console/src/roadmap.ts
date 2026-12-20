export const issues = "https://github.com/HimanshuBhardwaj2398/meditation-assistant/issues";

export function roadmapUrl(value?: string) {
  if (!value || !URL.canParse(value)) return;
  const url = new URL(value);
  if (url.origin !== "https://linear.app" || url.username || url.password || url.pathname === "/")
    return;
  return url.href;
}

export function suggestionUrl(topic: string) {
  const query = new URLSearchParams({
    title: "Suggestion for " + topic,
    body: "What would you like to change?\n\n\nHow would it help?\n\n\nOptional example (please omit personal details)\n",
  });
  return issues + "/new?" + query;
}
