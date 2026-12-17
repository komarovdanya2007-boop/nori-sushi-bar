<script lang="ts">
  import type { Snippet } from 'svelte';

  let { title, description, children }: { title: string; description?: string; children: Snippet } = $props();
</script>

<div class="container page auth-page">
  <section class="auth-frame" aria-labelledby="auth-title">
    <div class="auth-photo" aria-hidden="true">
      <img src="/api/photos/system/welcome.jpg" alt="" width="1536" height="1024" />
    </div>
    <div class="auth-body">
      <div class="page-heading">
        <h1 id="auth-title">{title}</h1>
        {#if description}<p>{description}</p>{/if}
      </div>
      {@render children()}
    </div>
  </section>
</div>

<style>
  .auth-page { max-width: 1010px; padding-block: clamp(24px, 6vw, 72px); }
  .auth-frame {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(340px, .92fr);
    min-height: 470px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 24px;
    overflow: hidden;
  }
  .auth-photo { position: relative; background: #26171a; }
  .auth-photo img { width: 100%; height: 100%; position: absolute; object-fit: cover; object-position: 63% 55%; }
  .auth-photo::after { content: ''; position: absolute; inset: 0; background: linear-gradient(160deg, #1b101426, transparent 48%, #130b10a8); }
  .auth-body { align-self: center; padding: clamp(24px, 5vw, 50px); min-width: 0; }
  .page-heading { margin-bottom: 22px; }
  .page-heading h1 { margin: 0; font-size: clamp(1.9rem, 3.8vw, 2.85rem); }
  .page-heading p { margin-top: 9px; font-size: .92rem; overflow-wrap: anywhere; }
  @media (max-width: 650px) {
    .auth-frame { grid-template-columns: minmax(0, 1fr); min-height: 0; border-radius: 19px; }
    .auth-photo { height: clamp(95px, 24vw, 130px); }
    .auth-photo img { object-position: 58% 52%; }
    .auth-photo::after { background: linear-gradient(0deg, #120a0ea1, transparent 55%); }
  }
</style>
