import { clarification, workspaces } from './local-guide-grounding.mjs';

const normalize = value => ` ${value.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()} `;
export const guideText = normalize;
export const mentions = (text, phrases) => phrases.some(phrase => text.includes(normalize(phrase)));
export const asksNext = text => mentions(text, ['what next', 'what should i do next', 'what do i do now', 'next step']);
export const helpForm = (help, workflow) => Array.isArray(help?.forms)
  ? help.forms.slice(0, 4).find(form => form?.workflow === workflow)
  : undefined;

export function checkedHelp(articles, source, options) {
  const article = articles.find(guide => guide.id === source);
  if (!article) return null;
  const { href, ...content } = options;
  return { ...clarification, ...content, checked: true, generationMs: null,
    workspace: href ? { href, label: workspaces[href].label } : null,
    sources: [{ id: article.id, title: article.title }] };
}
