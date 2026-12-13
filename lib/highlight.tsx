import type { ReactNode } from 'react';

const KW = /\b(from|import|const|await|async|return|def|for|in|if|else|true|false|None|True|False|new|let|export|default)\b/;

/** Tiny highlighter: strings, comments, keywords, numbers. Lines ending in «hl» get a highlight bar. */
export function highlight(code: string): ReactNode[] {
  return code.split('\n').map((raw, i) => {
    const hl = raw.includes('«hl»');
    const line = raw.replace('«hl»', '');
    const parts: ReactNode[] = [];
    const re = /("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|#.*$|\/\/.*$|\b\d+(?:\.\d+)?\b|\b[a-zA-Z_]+\b)/g;
    let last = 0;
    let m: RegExpExecArray | null;
    let k = 0;
    while ((m = re.exec(line))) {
      if (m.index > last) parts.push(line.slice(last, m.index));
      const t = m[0];
      const cls = t.startsWith('"') || t.startsWith("'") ? 't-s' : t.startsWith('#') || t.startsWith('//') ? 't-c' : /^\d/.test(t) ? 't-n' : KW.test(t) && t.match(KW)![0] === t ? 't-k' : null;
      parts.push(cls ? <span key={k++} className={cls}>{t}</span> : t);
      last = m.index + t.length;
    }
    if (last < line.length) parts.push(line.slice(last));
    return (
      <span key={i} className={hl ? 't-hl' : undefined}>
        <span className="ln">{i + 1}</span>
        {parts}
        {parts.length === 0 ? ' ' : null}
      </span>
    );
  });
}
