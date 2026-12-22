// Stored passages keep SuttaCentral's markdown scaffolding: a few "* Collection 10.51"
// breadcrumb bullets, a "# Title" line, and one line per paragraph ending in two spaces.
// Readers should see the teaching, so these helpers lift that scaffolding out.

export interface Passage {
  /** Breadcrumb items, e.g. ["Linked Discourses 36.6", "1. With Verses"]. */
  crumbs: string[];
  /** The "# Title" line, when the passage starts a discourse. */
  heading: string | null;
  /** Markdown with one blank line between paragraphs. */
  body: string;
}

export function splitPassage(text: string): Passage {
  const lines = text.replace(/\r\n?/g, "\n").split("\n");
  const crumbs: string[] = [];
  let i = 0;
  for (; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line) continue;
    if (!/^\*\s+/.test(line)) break;
    crumbs.push(line.replace(/^\*\s+/, ""));
  }
  let heading: string | null = null;
  const first = lines[i]?.trim() ?? "";
  if (/^#{1,6}\s+/.test(first)) {
    heading = first.replace(/^#{1,6}\s+/, "");
    i++;
  }
  const body = lines
    .slice(i)
    .join("\n")
    // A line ending in two spaces is a paragraph in these texts, not a soft break.
    .replace(/ {2,}\n/g, "\n\n")
    // Verse markers sometimes trail a line ("ordinary. >"); keep only leading ones.
    .replace(/\s+>\s*$/gm, "")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
  return { crumbs, heading, body };
}

/** A one-line excerpt without breadcrumbs, heading markers or a repeated title. */
export function cleanExcerpt(text: string, title?: string | null): string {
  let rest = text.replace(/^\s*(?:\*\s+[^*#\n]*)+/, "").replace(/^\s*#{1,6}\s*/, "");
  if (title && rest.toLowerCase().startsWith(title.toLowerCase())) rest = rest.slice(title.length);
  return rest
    .replace(/(^|\s)>(\s|$)/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

const translators: Record<string, string> = {
  sujato: "Bhikkhu Sujato",
  brahmali: "Bhikkhu Brahmali",
};

export function translatorName(uid?: string | null): string | null {
  if (!uid) return null;
  return translators[uid] ?? uid.charAt(0).toUpperCase() + uid.slice(1);
}
