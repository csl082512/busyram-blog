import { getCollection, type CollectionEntry } from 'astro:content';

export type Post = CollectionEntry<'posts'>;

export function sitePath(path = '') {
  return import.meta.env.BASE_URL.replace(/\/$/, '') + '/' + path.replace(/^\/+/, '');
}

export function postPath(post: Post) {
  return sitePath('posts/' + post.id.split('/').map(encodeURIComponent).join('/') + '/');
}

export function tagId(tag: string) {
  // Retain readable Chinese and Latin names; punctuation must stay inside one path segment.
  return /^[\p{L}\p{N}-]+$/u.test(tag) ? tag : '~' + Buffer.from(tag).toString('base64url');
}

export function tagPath(tag: string) {
  return sitePath('tags/' + encodeURIComponent(tagId(tag)) + '/');
}

export async function publishedPosts() {
  const posts = await getCollection('posts', ({ data }) => !data.draft);
  posts.sort((a, b) => b.data.date.getTime() - a.data.date.getTime() || a.id.localeCompare(b.id));
  // The same topic can be written AcFun/acfun. Use its oldest spelling so the
  // index and all links agree, including on case-insensitive filesystems.
  const key = (tag: string) => tag.normalize('NFC').toLowerCase();
  const spelling = new Map<string, string>();
  for (let i = posts.length - 1; i >= 0; i--) {
    for (const tag of posts[i].data.tags) {
      if (!spelling.has(key(tag))) spelling.set(key(tag), tag);
    }
  }
  return posts.map(post => ({
    ...post, data: {...post.data, tags: [...new Set(post.data.tags.map(tag => spelling.get(key(tag))!))]},
  }));
}

export function tagsFor(posts: Post[]) {
  const counts = new Map<string, number>();
  for (const post of posts) {
    for (const tag of post.data.tags) counts.set(tag, (counts.get(tag) ?? 0) + 1);
  }
  return [...counts].sort(([a, countA], [b, countB]) => countB - countA || a.localeCompare(b, 'zh-CN'));
}

export function isoDay(date: Date) {
  return beijingTime(date).slice(0, 10);
}

const beijing = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
});

export function beijingTime(date: Date) {
  return beijing.format(date);
}

export function listingSummary(post: Post) {
  const { weibo, title, description } = post.data;
  const first = title.replace(/…$/, '');
  return weibo && description.startsWith(first)
    ? description.slice(first.length).trimStart().replace(/^·\s*/, '')
    : description;
}

export const PAGE_SIZE = 48;

export function listingPages(posts: Post[]) {
  const count = Math.max(1, Math.ceil(posts.length / PAGE_SIZE));
  return Array.from({ length: count }, (_, index) => ({
    number: index + 1, count, total: posts.length,
    posts: posts.slice(index * PAGE_SIZE, (index + 1) * PAGE_SIZE),
  }));
}

export function listingUrl(root: string, number: number) {
  return number === 1 ? root : root + number + '/';
}
