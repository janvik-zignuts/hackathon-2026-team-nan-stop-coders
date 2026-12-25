export type CodeTokenKind = 'plain' | 'comment' | 'string' | 'keyword' | 'number' | 'function';
type CodeToken = { kind: CodeTokenKind; text: string };

/** The groups of PATTERN, in order. */
const KINDS: CodeTokenKind[] = ['comment', 'string', 'keyword', 'number', 'function'];
const PATTERN =
  /(\/\/.*$|#.*$)|("[^"]*"|'[^']*')|\b(function|const|let|return|if|else|for|while|new|of|in|class|public|static|int|def|import|from|not|None|null)\b|\b(\d+)\b|([A-Za-z_]\w*)(?=\()/g;

/** Splits one line of code for colouring. Close enough for JavaScript, Python and Java; it is not a parser. */
export function tokenise(line: string): CodeToken[] {
  const tokens: CodeToken[] = [];
  let end = 0;
  for (const match of line.matchAll(PATTERN)) {
    if (match.index > end) tokens.push({ kind: 'plain', text: line.slice(end, match.index) });
    const [text, ...groups] = match;
    const kind = KINDS[groups.findIndex((group) => group !== undefined)] ?? 'plain';
    tokens.push({ kind, text });
    end = match.index + text.length;
  }
  if (end < line.length) tokens.push({ kind: 'plain', text: line.slice(end) });
  return tokens;
}
