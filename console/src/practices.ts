// A weekly rhythm of original prompts, using the reader's local day.
export const practices = [
  "Recall a moment today when you felt at ease. What helped?",
  "Before you open your next message, pause for one breath. Notice what you expect.",
  "During one conversation, listen until the other person finishes before planning your reply.",
  "Take a few steps slowly. Feel the weight shift from one foot to the other.",
  "Notice a moment of impatience today. Where do you feel it in your body?",
  "Think of someone who made your day easier. Find a small way to thank them.",
  "As you drink a glass of water, notice its temperature and the sensation of swallowing.",
];

export function todaysPractice(date = new Date()) {
  return practices[date.getDay()];
}
