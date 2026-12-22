import { Link } from "react-router";
import { ArrowRight, Star } from "lucide-react";
import "./why.css";

const loops = [
  {
    name: "Wanting",
    text: "Reaching for the next thing, then the next. The satisfaction never quite stays.",
  },
  {
    name: "Comparing",
    text: "Measuring yourself against others and coming out better or worse. Neither one feels like peace.",
  },
  {
    name: "Feeling stuck",
    text: "Replaying the same worries and habits, knowing they do not help, and doing them anyway.",
  },
];

export const feedbackUrl =
  "https://github.com/HimanshuBhardwaj2398/meditation-assistant/issues/new?title=" +
  encodeURIComponent("Feedback on Inward");

// Static, so it shows straight away, even while the server wakes up.
export function Why() {
  return (
    <main className="container why" data-scene="why">
      <header className="why-intro">
        <p className="why-eyebrow">Why Inward</p>
        <h1>Most of us know the feeling.</h1>
        <p className="why-lead">
          You get the thing you wanted, and by evening the glow has faded. You scroll past someone
          else’s life, and yours suddenly looks smaller. You make the same promise to yourself you
          made last month. None of this means something is wrong with you. It is how minds work,
          and people have been noticing it for a very long time.
        </p>
      </header>

      <section aria-labelledby="loops-title">
        <h2 id="loops-title">The loops we get caught in</h2>
        <dl className="loops">
          {loops.map(({ name, text }) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd>{text}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section aria-labelledby="noticed-title">
        <h2 id="noticed-title">What the early teachings noticed</h2>
        <p>
          About 2,500 years ago, the Buddha described these patterns with surprising precision:
          how wanting arises, why it never settles, and how plain, patient attention can loosen its
          grip. His talks were memorised by his students, later written down in Pali, and are now
          translated into clear English. They read less like scripture and more like practical
          conversations about the mind.
        </p>
        <figure className="why-quote">
          <blockquote>
            “It’s like a person who is struck with an arrow, only to be struck with a second
            arrow.”
          </blockquote>
          <figcaption>
            On how pain becomes suffering.{" "}
            <Link to="/reader?document=2337">An Arrow, Linked Discourses 36.6</Link>
          </figcaption>
        </figure>
      </section>

      <section aria-labelledby="today-title">
        <h2 id="today-title">What Inward does today</h2>
        <ol className="why-steps">
          <li>
            <strong>Ask in your own words.</strong> Inward searches 4,050 discourses from the Pali
            Canon and writes a short answer that points to the passages it used.
          </li>
          <li>
            <strong>Check every answer.</strong> The sources are always shown, so you never have
            to take an AI’s word for anything.
          </li>
          <li>
            <strong>Read the teachings themselves,</strong> starting from situations you might
            recognise. The translations are by Bhikkhu Sujato, shared freely by{" "}
            <a href="https://suttacentral.net" target="_blank" rel="noopener noreferrer">
              SuttaCentral
            </a>
            .
          </li>
        </ol>
        <div className="why-actions">
          <Link className="why-primary" to="/ask">
            Ask a question <ArrowRight size={17} aria-hidden="true" />
          </Link>
          <Link className="why-secondary" to="/reader">
            Read the teachings
          </Link>
        </div>
      </section>

      <section aria-labelledby="not-title">
        <h2 id="not-title">What Inward is not</h2>
        <p>
          Inward is not a teacher, a therapist, or a replacement for either. Its answers are
          written by an AI model and can miss the point or get things wrong, which is why the
          sources are always one click away. If you are going through something heavy, please reach
          out to someone you trust or a local support line.
        </p>
      </section>

      <section aria-labelledby="going-title" className="why-going">
        <h2 id="going-title">Where it is going</h2>
        <p>
          Inward is an early, free project, built in the open. The aim is simple: to help anyone,
          Buddhist or not, bring a little more awareness to the moments that keep them stuck.
          Questions and answers are the first step.
        </p>
        <h3>Ideas we are exploring next, not promises</h3>
        <ol className="why-path">
          <li>
            <span>Now</span>
            Questions and answers, grounded in the early texts.
          </li>
          <li>
            <span>An idea</span>
            Short guided practices you can do in a few minutes, linked to what you asked.
          </li>
          <li>
            <span>Another idea</span>
            Gentle reflections to come back to, so an insight can become a habit.
          </li>
        </ol>
      </section>

      <section aria-labelledby="shape-title" className="why-shape">
        <h2 id="shape-title">Help shape it</h2>
        <p>
          Did a question land, or miss? Did a passage help? Your feedback decides what comes next.
        </p>
        <div className="why-actions">
          <a className="why-primary" href={feedbackUrl} target="_blank" rel="noopener noreferrer">
            Share feedback
          </a>
          <Link className="why-secondary" to="/guide">
            How it works: search, sources, research
          </Link>
          <a
            className="why-secondary"
            href="https://github.com/HimanshuBhardwaj2398/meditation-assistant"
            target="_blank"
            rel="noopener noreferrer"
          >
            <Star size={16} aria-hidden="true" /> Star on GitHub
          </a>
        </div>
        <p className="why-small">Feedback opens a draft on GitHub. Please leave out personal details.</p>
      </section>
    </main>
  );
}
