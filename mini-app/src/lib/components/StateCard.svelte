<script lang="ts">
  import { PackageOpen } from '@lucide/svelte';
  import type { Snippet } from 'svelte';

  let { title, message, action, href, onAction, icon }: {
    title: string; message?: string; action?: string; href?: string; onAction?: () => void; icon?: Snippet;
  } = $props();
</script>

<div class="state-card">
  <div class="state-icon" aria-hidden="true">
    {#if icon}{@render icon()}{:else}<PackageOpen size={29} strokeWidth={1.6} />{/if}
  </div>
  <h2>{title}</h2>
  {#if message}<p>{message}</p>{/if}
  {#if action && href}<a class="button primary" {href}>{action}</a>
  {:else if action && onAction}<button class="button secondary" onclick={onAction}>{action}</button>{/if}
</div>

<style>
  .state-card { padding: clamp(25px, 6vw, 58px) 20px; text-align: center; display: grid; justify-items: center; gap: 12px; background: var(--surface); border-radius: var(--radius); border: 1px solid var(--border); }
  .state-icon { color: var(--accent); display: grid; place-items: center; width: 61px; height: 61px; border-radius: 18px; background: var(--red-tint); }
  h2 { font-size: clamp(1.25rem, 3.4vw, 1.65rem); letter-spacing: -.035em; }
  p { color: var(--muted); line-height: 1.6; max-width: 46ch; font-size: .94rem; }
  .button { margin-top: 6px; }
</style>
