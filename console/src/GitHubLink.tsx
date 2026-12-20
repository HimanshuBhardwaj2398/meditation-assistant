import { Star } from "lucide-react";

export function GitHubLink() {
  return (
    <a
      className="github-link"
      href="https://github.com/HimanshuBhardwaj2398/meditation-assistant"
      aria-label="Star on GitHub (opens in a new tab)"
      target="_blank"
      rel="noopener noreferrer"
    >
      <Star size={17} aria-hidden="true" />
      <span><span className="star-prefix">Star on </span>GitHub</span>
    </a>
  );
}
