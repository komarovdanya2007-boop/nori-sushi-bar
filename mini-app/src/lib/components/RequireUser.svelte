<script lang="ts">
  import type { Snippet } from 'svelte';
  import { LockKeyhole } from '@lucide/svelte';
  import { page } from '$app/state';
  import { useApp } from '$lib/app.svelte';
  import { authLink } from '$lib/auth-links';
  import StateCard from './StateCard.svelte';

  let { children, admin = false }: { children: Snippet; admin?: boolean } = $props();
  const app = useApp();
  let loginUrl = $derived(authLink('/login', page.url.pathname + page.url.search));
</script>

{#snippet lock()}<LockKeyhole size={27} strokeWidth={1.6} />{/snippet}

{#if app.phase === 'loading'}
  <p class="message" role="status">Загружаем данные…</p>
{:else if app.phase === 'error'}
  <StateCard title="Не удалось загрузить данные" message={app.issue} action="Повторить" onAction={app.loadSession} />
{:else if app.phase === 'guest'}
  <StateCard title="Войдите в аккаунт" message="Войдите по электронной почте, чтобы открыть этот раздел." action="Войти" href={loginUrl} icon={lock} />
{:else if admin && !app.profile?.is_admin}
  <StateCard title="Раздел для сотрудников" message="Для входа нужен аккаунт администратора." icon={lock} />
{:else}
  {@render children()}
{/if}
