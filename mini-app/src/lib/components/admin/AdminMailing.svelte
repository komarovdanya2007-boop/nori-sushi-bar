<script lang="ts">
  import { onMount } from 'svelte';
  import { Send } from '@lucide/svelte';
  import { api, errorMessage, useApp } from '$lib/app.svelte';
  import StateCard from '../StateCard.svelte';

  type Mailing = {
    recipients: number;
    report: { total: number; delivered: number; failed: number; running: boolean; demo: boolean } | null;
  };
  const app = useApp();
  let mailing = $state<Mailing>();
  let text = $state('');
  let file = $state<File>();
  let photoUrl = $state('');
  let preview = $state(false);
  let problem = $state('');
  let busy = $state(false);
  let fileInput = $state<HTMLInputElement>();
  let key = '';
  let limit = $derived(file ? 1024 : 4096);

  async function load(background = false) {
    if (!background) problem = '';
    try { mailing = await api<Mailing>('admin/mailing'); }
    catch (error) { if (!background) problem = errorMessage(error); }
  }

  onMount(() => {
    void load();
    const timer = setInterval(() => {
      if (mailing?.report?.running) void load(true);
    }, 2000);
    return () => {
      clearInterval(timer);
      if (photoUrl) URL.revokeObjectURL(photoUrl);
    };
  });

  function chooseFile(event: Event) {
    if (photoUrl) URL.revokeObjectURL(photoUrl);
    file = (event.currentTarget as HTMLInputElement).files?.[0];
    photoUrl = file ? URL.createObjectURL(file) : '';
  }

  function clearFile() {
    if (photoUrl) URL.revokeObjectURL(photoUrl);
    file = undefined;
    photoUrl = '';
    if (fileInput) fileInput.value = '';
  }

  function showPreview(event: SubmitEvent) {
    event.preventDefault();
    problem = '';
    if (!text.trim() && !file) { problem = 'Добавьте текст или фотографию.'; return; }
    if (text.trim().length > limit) { problem = `Сократите текст до ${limit} символов.`; return; }
    if (file && file.size > 5 * 1024 * 1024) { problem = 'Фото должно занимать до 5 МБ.'; return; }
    key = crypto.randomUUID();
    preview = true;
  }

  async function send() {
    if (busy) return;
    busy = true;
    problem = '';
    const form = new FormData();
    form.set('request_id', key);
    form.set('text', text);
    if (file) form.set('photo', file);
    try {
      mailing = await api<Mailing>('admin/mailing', 'POST', form);
      preview = false;
      text = '';
      clearFile();
      app.notice(app.profile?.demo ? 'Локальная проверка рассылки запущена' : 'Рассылка запущена');
    } catch (error) { problem = errorMessage(error); }
    finally { busy = false; }
  }
</script>

{#if mailing}
  <section class="stack">
    {#if app.profile?.demo}<p class="message">Локальная проверка рассылки. Письма не отправляются.</p>{/if}
    {#if mailing.report}
      <div class="panel">
        <h2>{mailing.report.running ? 'Рассылка выполняется' : 'Последняя рассылка'}</h2>
        <p class="muted">Получателей {mailing.report.total} · {mailing.report.demo ? 'Проверено' : 'Доставлено'} {mailing.report.delivered} · Ошибок {mailing.report.failed}</p>
      </div>
    {/if}
    {#if preview}
      <div class="panel stack">
        <h2>Предпросмотр рассылки</h2>
        <div class="preview">
          {#if photoUrl}<img src={photoUrl} alt="Фото рассылки" />{/if}
          {#if text}<p>{text}</p>{/if}
        </div>
        <p class="muted">Получателей: {mailing.recipients}</p>
        {#if problem}<p class="message error" role="alert">{problem}</p>{/if}
        <div class="inline-actions">
          <button type="button" class="button primary" disabled={busy || mailing.report?.running} onclick={send}><Send size={17} />{busy ? 'Запускаем…' : 'Подтвердить рассылку'}</button>
          <button type="button" class="button secondary" disabled={busy} onclick={() => { preview = false; problem = ''; }}>Исправить</button>
        </div>
      </div>
    {:else}
      <form class="panel stack" onsubmit={showPreview}>
        <h2>Новое сообщение</h2>
        <label class="field">Текст<textarea rows="5" maxlength={limit} bind:value={text}></textarea><small>До {limit} символов.</small></label>
        <label class="field">Фото (необязательно)<input type="file" accept="image/jpeg,image/png" bind:this={fileInput} onchange={chooseFile} />{#if file}<small>{file.name}</small>{/if}</label>
        {#if file}<div><button type="button" class="button quiet" onclick={clearFile}>Убрать фото</button></div>{/if}
        {#if problem}<p class="message error" role="alert">{problem}</p>{/if}
        <div><button class="button primary" type="submit" disabled={mailing.report?.running}>Предпросмотр</button></div>
      </form>
    {/if}
  </section>
{:else if problem}
  <StateCard title="Не удалось загрузить рассылки" message={problem} action="Повторить" onAction={() => load()} />
{:else}
  <p class="message" role="status">Загружаем данные…</p>
{/if}

<style>
  .stack h2 { margin: 0; }
  .preview { width: min(100%, 520px); border: 1px solid var(--border); border-radius: 12px; background: var(--raised); overflow: hidden; }
  .preview img { width: 100%; max-height: 380px; object-fit: contain; }
  .preview p { padding: 14px; white-space: pre-wrap; overflow-wrap: anywhere; }
</style>
