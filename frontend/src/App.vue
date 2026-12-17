<template>
  <div class="app-shell">
    <header>
      <span class="randers-logo" aria-hidden="true" />
      <h1>Anlægskartotek</h1>

      <nav class="app-navigation" aria-label="Hovedmenu">
        <RouterLink class="app-navigation__link" to="/">Forside</RouterLink>
      </nav>
    </header>

    <RouterView />
  </div>
</template>