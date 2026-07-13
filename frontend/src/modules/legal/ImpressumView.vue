<script setup lang="ts"></script>

<template>
  <div class="container py-5" style="max-width: 720px">
    <router-link class="small text-decoration-none" :to="{ name: 'login' }">&larr; Zurück zum Login</router-link>

    <h1 class="h3 mt-3 mb-3">Impressum</h1>

    <div class="alert alert-warning small">
      <strong>Platzhalter.</strong> Vom Verein ausfüllen und einmalig rechtlich prüfen lassen.
      Für ein rein internes, login-geschütztes Tool besteht oft keine Impressumspflicht (§ 5 DDG) —
      eine Angabe schadet aber nicht.
    </div>

    <p>Angaben gemäß § 5 DDG (Digitale-Dienste-Gesetz):</p>

    <address class="mb-4">
      <strong>[Vereinsname e. V.]</strong><br />
      [Straße und Hausnummer]<br />
      [PLZ Ort]<br />
      Deutschland
    </address>

    <h2 class="h6">Vertreten durch</h2>
    <p>[Vorstand gemäß § 26 BGB, Name(n)]</p>

    <h2 class="h6">Registereintrag</h2>
    <p>Eintragung im Vereinsregister.<br />Registergericht: [Amtsgericht]<br />Registernummer: [VR-Nr.]</p>

    <h2 class="h6">Kontakt</h2>
    <p>E-Mail: [kontakt@verein.example]<br />Telefon: [optional]</p>

    <h2 class="h6">Umsatzsteuer-ID</h2>
    <p>[falls vorhanden, USt-IdNr. nach § 27a UStG — sonst entfernen]</p>

    <p class="text-muted small mt-4">
      Hinweis: Dieser Dienst ist ein internes Verwaltungswerkzeug des Vereins und nur für angemeldete
      Mitglieder/Funktionsträger zugänglich.
    </p>
  </div>
</template>
