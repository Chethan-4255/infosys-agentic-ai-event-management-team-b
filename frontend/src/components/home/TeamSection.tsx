import { ArrowUpRight } from "lucide-react";
import Photo from "../ui/Photo";
import GitHubMark, { REPO_URL } from "../ui/GitHubMark";

const TEAM = [
  {
    name: "Chethan",
    github: "Chethan-4255",
    role: "Team lead, full stack",
    work: "Built the database, migrations and log in, and worked on most of the rest of the app: the website, the AI agent and its tools, Docker and hosting. As team lead, also joined the parts together and fixed problems across the project.",
  },
  {
    name: "Eshani",
    github: "Esha034",
    role: "Backend APIs",
    work: "The events, venues and registrations APIs and the rules behind them, such as seat counts and venue clashes.",
  },
  {
    name: "Divya",
    github: "divyapatil5259-wq",
    role: "AI agent",
    work: "The LangGraph agent, the tools it runs and the chat endpoint the assistant talks to.",
  },
  {
    name: "Ojaswini",
    github: "OjaswiniChaitanya",
    role: "Knowledge base (RAG)",
    work: "The policy documents and the search over them, which the assistant answers rule questions from.",
  },
  {
    name: "Kalaiselvam",
    github: "tkkalaiselvam-droid",
    role: "Frontend",
    work: "The log in, sign up, events and venues pages.",
  },
  {
    name: "Keerthana",
    github: "kuchikeerthana-eng",
    role: "Frontend",
    work: "The registrations, assistant and host console pages.",
  },
];

/** Who built the project, with a link to each person's GitHub profile and to the code. */
export default function TeamSection() {
  return (
    <section id="team" className="wrap scroll-mt-16 pt-24">
      <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h2 className="text-3xl sm:text-4xl">The team behind EventAI</h2>
          <p className="mt-4 max-w-[60ch] text-ink-2">
            Team B built this during the Infosys Springboard internship. The code is open on GitHub, so anyone can read
            it, run it or build on it.
          </p>
        </div>
        <a href={REPO_URL} target="_blank" rel="noreferrer" className="btn btn-secondary shrink-0 self-start lg:self-auto">
          <GitHubMark className="h-[18px] w-[18px]" /> View the code on GitHub
        </a>
      </div>

      <ul className="mt-10 grid gap-x-10 border-t border-ink sm:grid-cols-2 lg:grid-cols-3">
        {TEAM.map((member) => (
          <li key={member.github} className="flex gap-4 border-b border-line py-6">
            <span className="relative h-12 w-12 shrink-0 overflow-hidden rounded-full bg-paper">
              <Photo src={`https://github.com/${member.github}.png?size=96`} alt="" sizes="48px" />
            </span>
            <div className="min-w-0">
              <a
                href={`https://github.com/${member.github}`}
                target="_blank"
                rel="noreferrer"
                className="group inline-flex items-center gap-1 text-lg font-medium hover:text-accent"
              >
                {member.name}
                <ArrowUpRight className="h-4 w-4 text-ink-3 group-hover:text-accent" aria-hidden />
                <span className="sr-only">on GitHub, opens in a new tab</span>
              </a>
              <p className="text-sm font-semibold text-accent-strong">{member.role}</p>
              <p className="mt-2 text-[15px] text-ink-2">{member.work}</p>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
