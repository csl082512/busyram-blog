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
  return posts.sort((a, b) => b.data.date.getTime() - a.data.date.getTime() || a.id.localeCompare(b.id));
}

export function tagsFor(posts: Post[]) {
  const counts = new Map<string, number>();
  for (const post of posts) {
    for (const tag of post.data.tags) counts.set(tag, (counts.get(tag) ?? 0) + 1);
  }
  return [...counts].sort(([a, countA], [b, countB]) => countB - countA || a.localeCompare(b, 'zh-CN'));
}

export function isoDay(date: Date) {
  return date.toISOString().slice(0, 10);
}
