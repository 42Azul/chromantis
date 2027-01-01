import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import { unified } from '@astrojs/markdown-remark';
import markdownLinks from './scripts/markdown-links.mjs';

export default defineConfig({
  site: process.env.DOCS_SITE || 'https://42azul.github.io',
  base: process.env.DOCS_BASE ?? '/chromantis',
  trailingSlash: 'always',
  markdown: { processor: unified({ remarkPlugins: [markdownLinks] }) },
  integrations: [
    starlight({
      title: 'Chromantis',
      description: 'Instala, usa y mantén tu archivo familiar de fotos.',
      defaultLocale: 'es',
      locales: {
        es: { label: 'Español', lang: 'es' },
      },
      social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/42Azul/chromantis' }],
      customCss: ['./src/styles/chromantis.css'],
      sidebar: [
        { label: 'Primeros pasos', items: ['start/install', 'start/private-access'] },
        { label: 'Usar Chromantis', items: ['use/family', 'use/telegram', 'use/android'] },
        { label: 'Mantener tu archivo', items: ['operate/maintenance', 'operate/configuration'] },
        { label: 'Referencia', items: ['reference/api', 'reference/experiments', 'reference/mcp', 'reference/contributing'] },
      ],
    }),
  ],
});
