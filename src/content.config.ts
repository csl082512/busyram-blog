import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

const posts = defineCollection({
  loader: glob({ base: './src/content/posts', pattern: '**/*.md' }),
  schema: ({ image }) => z.object({
    title: z.string().trim().min(1),
    description: z.string().trim().min(1),
    date: z.coerce.date(),
    tags: z.array(z.string().trim().min(1)).default([]).transform(tags => [...new Set(tags)]),
    draft: z.boolean().default(false),
    cover: z.object({ src: image(), alt: z.string().min(1) }).optional(),
    weibo: z.object({ 编号: z.string(), 发布者: z.string(), 类型: z.string() }).optional(),
  }),
});

export const collections = { posts };
