<template>
  <div class="app-shell">
    <header>
      <span class="randers-logo" aria-hidden="true" />
      <h1>Vedligeholdelse af anlægskartoteket</h1>

      <nav class="app-navigation" aria-label="Hovedmenu">
        <RouterLink class="app-navigation__link" to="/">Regnskabsår</RouterLink>
      </nav>
    </header>

    <RouterView />
  </div>
</template>

<style scoped>
.app-shell > header {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  align-items: center;
  justify-content: space-between;
  gap: var(--space-6);
  padding: var(--space-4) max(16px, calc((100% - 1440px) / 2));
  background: var(--randers-color-primary);
}

.randers-logo {
  justify-self: start;
  flex: none;
  width: 20rem;
  height: 4.5rem;
  background-image: url("https://www.randers.dk/static/logo.svg");
  background-position: 1.5rem 0.5rem;
  background-size: 85%;
  background-repeat: no-repeat;
  filter: brightness(0) saturate(100%) invert(20%) sepia(9%) saturate(7487%) hue-rotate(200deg) brightness(94%) contrast(95%);
}

.app-shell > header h1 {
  margin: 0;
  justify-self: center;
  color: var(--color-surface);
  font-size: var(--font-size-2xl);
  white-space: nowrap;
}

.app-navigation {
  display: flex;
  justify-self: end;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-1-5);
}

.app-navigation__link {
  display: inline-flex;
  align-items: center;
  padding: var(--space-2-25) var(--space-3-25);
  border-radius: var(--radius-control);
  color: #e6eff6;
  font-weight: 600;
  text-decoration: none;
  transition:
    background-color 120ms ease,
    border-color 120ms ease,
    color 120ms ease;
}

.app-navigation__link:hover {
  background: rgb(255 255 255 / 12%);
  color: var(--color-surface);
}

.app-navigation__link.router-link-active {
  background: var(--color-surface);
  color: var(--randers-color-primary);
}

.app-navigation__link:focus-visible {
  outline: 2px solid var(--color-surface);
  outline-offset: 3px;
}

@media (max-width: 700px) {
  .app-shell > header {
    align-items: flex-start;
    flex-direction: column;
    gap: var(--space-3);
  }
}
</style>