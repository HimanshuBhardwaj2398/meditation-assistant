export const collections = new Map([
  ["dn", "Long Discourses"],
  ["mn", "Middle Discourses"],
  ["sn", "Linked Discourses"],
  ["an", "Numbered Discourses"],
  ["kp", "Short Passages"],
  ["dhp", "Sayings of the Dhamma"],
  ["ud", "Inspired Sayings"],
  ["iti", "It Was Said"],
  ["snp", "The Sutta Collection"],
  ["thag", "Verses of the Senior Monks"],
  ["thig", "Verses of the Senior Nuns"],
]);

export interface TextRecord {
  uid: string;
  collection: string;
  title: string;
  body: string;
}

export function fold(value: string) {
  return value.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/\s+/gu, " ").trim();
}

export function code(uid: string) {
  return uid.replace(/^([a-z]+)/, "$1 ").toUpperCase();
}

/** "an10.52" -> "Numbered Discourses 10.52"; falls back to the code. */
export function collectionLabel(uid?: string | null) {
  const match = uid?.toLowerCase().match(/^([a-z]+)(.*)$/);
  if (!match) return null;
  const name = collections.get(match[1]);
  return name ? (name + " " + match[2]).trim() : code(uid!);
}

export function indexTexts(texts: TextRecord[]) {
  const order = [...collections.keys()];
  const collator = new Intl.Collator("en", { numeric: true });
  return texts
    .map((text) => ({
      ...text,
      name: fold(text.title),
      searchable: fold(text.body),
    }))
    .sort(
      (a, b) =>
        order.indexOf(a.collection) - order.indexOf(b.collection) || collator.compare(a.uid, b.uid),
    );
}

export function search(texts: ReturnType<typeof indexTexts>, collection: string, input: string) {
  const phrase = fold(input);
  const id = phrase.replaceAll(" ", "");
  const scoped = collection ? texts.filter((t) => t.collection === collection) : texts;
  if (!phrase) return scoped;
  const exact = scoped.find((t) => t.uid === id);
  if (exact) return [exact];
  const titles = [],
    matches = [];
  for (const t of scoped) {
    if (t.name.includes(phrase) || t.uid.startsWith(id)) titles.push(t);
    else if (t.searchable.includes(phrase)) matches.push(t);
  }
  return [...titles, ...matches];
}
