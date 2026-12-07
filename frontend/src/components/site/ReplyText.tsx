import { ReactNode } from "react";
import Link from "next/link";

/**
 * The assistant's reply with the little Markdown it is allowed to use: **bold**,
 * *italic*, `code`, "### " headings, bullet and numbered lists, and links. Everything
 * else is shown as plain text. React escapes the text, so a reply cannot inject HTML.
 */
export default function ReplyText({ text }: { text: string }) {
  return <div className="space-y-2">{blocks(text)}</div>;
}

const INLINE = /(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`|\[[^\]]+\]\([^)\s]+\))/g;

function inline(text: string, key: string): ReactNode[] {
  return text.split(INLINE).map((part, index) => {
    const id = `${key}-${index}`;
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={id} className="font-semibold">{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return <code key={id} className="font-mono text-[0.92em]">{part.slice(1, -1)}</code>;
    }
    const link = part.match(/^\[([^\]]+)\]\(([^)\s]+)\)$/);
    if (link) {
      const [, label, href] = link;
      if (href.startsWith("/")) return <Link key={id} href={href} className="link">{label}</Link>;
      if (/^https?:\/\//.test(href)) {
        return <a key={id} href={href} target="_blank" rel="noopener noreferrer" className="link">{label}</a>;
      }
      return label;
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return <em key={id}>{part.slice(1, -1)}</em>;
    }
    return part;
  });
}

type Block =
  | { kind: "heading"; text: string }
  | { kind: "paragraph"; lines: string[] }
  | { kind: "list"; ordered: boolean; items: string[] };

function blocks(text: string): ReactNode[] {
  const found: Block[] = [];
  const last = () => found[found.length - 1];

  for (const raw of text.replace(/\r\n/g, "\n").split("\n")) {
    const line = raw.trimEnd();
    if (!line.trim()) {
      found.push({ kind: "paragraph", lines: [] });
      continue;
    }
    const heading = line.match(/^\s*#{1,6}\s+(.*)$/);
    const bullet = line.match(/^\s*[-*•]\s+(.*)$/);
    const numbered = line.match(/^\s*\d+[.)]\s+(.*)$/);
    if (heading) {
      found.push({ kind: "heading", text: heading[1] });
    } else if (bullet || numbered) {
      const ordered = Boolean(numbered);
      const item = (bullet ?? numbered)![1];
      const current = last();
      if (current?.kind === "list" && current.ordered === ordered) current.items.push(item);
      else found.push({ kind: "list", ordered, items: [item] });
    } else {
      const current = last();
      if (current?.kind === "paragraph") current.lines.push(line.trim());
      else found.push({ kind: "paragraph", lines: [line.trim()] });
    }
  }

  return found
    .filter((block) => block.kind !== "paragraph" || block.lines.length > 0)
    .map((block, index) => {
      const key = `b${index}`;
      if (block.kind === "heading") {
        return <p key={key} className="pt-1 font-semibold text-ink">{inline(block.text, key)}</p>;
      }
      if (block.kind === "list") {
        const List = block.ordered ? "ol" : "ul";
        return (
          <List key={key} className={`space-y-1 pl-5 ${block.ordered ? "list-decimal" : "list-disc"}`}>
            {block.items.map((item, itemIndex) => (
              <li key={`${key}-${itemIndex}`}>{inline(item, `${key}-${itemIndex}`)}</li>
            ))}
          </List>
        );
      }
      return (
        <p key={key}>
          {block.lines.map((line, lineIndex) => (
            <span key={`${key}-${lineIndex}`}>
              {lineIndex > 0 && <br />}
              {inline(line, `${key}-${lineIndex}`)}
            </span>
          ))}
        </p>
      );
    });
}
