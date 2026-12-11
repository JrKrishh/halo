import { Link } from "react-router-dom";
import { ArrowRight, ArrowUpRight } from "lucide-react";
import { projects } from "@/data/projects";

/**
 * "The Shipping Ledger" — see design/HERO-BRIEF.md.
 *
 * The subject builds systems of record, so the hero IS one: a manifest of
 * real production software. No split columns, no badge, no CTA pair, no stat
 * tiles — the ledger rows are the proof, the numbers, and the calls to
 * action all at once. Availability is the last open row, not a pill.
 */

/** Client descriptors for the "built for" column — presentation-only. */
const BUILT_FOR: Record<string, string> = {
  "steel-flow": "steel trading co.",
  "womens-zone": "clothing retailer",
  "the-signature": "cakes & pastries shop",
  prepli: "govt-exam aspirants",
};

const Hero = () => {
  const production = projects.filter((p) => p.status === "Production");

  return (
    <section className="relative overflow-hidden pt-28 pb-16 sm:pt-32 sm:pb-20">
      <div className="container-page">
        {/* Document header — marginalia, like the top rule of a ledger page. */}
        <div className="animate-rise flex items-baseline justify-between gap-4 border-b border-line pb-3">
          <p className="mono text-[11px] uppercase tracking-[0.18em] text-ink-tertiary">
            Boopathi Raja — Full-stack &amp; AI engineer
          </p>
          <p className="mono hidden text-[11px] uppercase tracking-[0.18em] text-ink-tertiary sm:block">
            India · IST (UTC+05:30)
          </p>
        </div>

        {/* The statement. */}
        <h1
          className="animate-rise mt-10 font-display font-bold leading-[0.98] text-ink"
          style={{ animationDelay: "60ms", fontSize: "clamp(3rem, 8.5vw, 7rem)" }}
        >
          I build software
          <br />
          <span className="whitespace-nowrap">
            <span className="text-accent">that ships.</span>
            {production.length > 0 && (
              <span aria-hidden="true" className="animate-stamp mono ml-4 inline-block">
                In production ×{production.length}
              </span>
            )}
          </span>
        </h1>

        {/* Margin note — the one deliberate alignment break on the page. */}
        <p
          className="animate-rise ml-auto mt-8 max-w-[34ch] text-pretty text-[17px] leading-relaxed
                     text-ink-secondary lg:text-right"
          style={{ animationDelay: "120ms" }}
        >
          Billing systems in real shops, AI agents that do real work, inference
          infrastructure from first principles — each entry below labelled
          honestly with how far it got.
        </p>

        {/* The ledger. */}
        <ul className="mt-10">
          {production.map((project, i) => (
            <li key={project.slug} className="animate-rise">
              <Link to={`/work/${project.slug}`} className="group grid grid-cols-[2.5rem_1fr_2rem]">
                <span className="mono text-sm text-ink-tertiary">{String(i + 1).padStart(2, "0")}</span>
                <span className="font-display text-lg font-semibold text-ink">{project.name}</span>
                <span className="mono text-xs text-ink-tertiary">
                  {BUILT_FOR[project.slug] ?? project.category.toLowerCase()}
                </span>
                <ArrowRight className="size-4 text-ink-tertiary" />
              </Link>
            </li>
          ))}

          {/* The open slot — availability as a ledger entry, not a badge. */}
          <li className="animate-rise">
            <a href="/#contact" className="group grid grid-cols-[2.5rem_1fr_2rem]">
              <span className="mono text-sm text-ink-tertiary">{String(production.length + 1).padStart(2, "0")}</span>
              <span className="font-display text-lg font-semibold text-ink-secondary">Your project</span>
              <span className="mono text-xs text-accent">accepting work</span>
            </a>
          </li>
        </ul>

        <div className="mt-4 flex justify-end">
          <Link to="/work" className="group mono inline-flex h-11 items-center gap-1.5 text-xs text-ink-secondary">
            browse all {projects.length} projects
            <ArrowUpRight className="size-3.5" />
          </Link>
        </div>
      </div>
    </section>
  );
};

export default Hero;
