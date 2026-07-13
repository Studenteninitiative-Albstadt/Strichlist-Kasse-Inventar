<script setup lang="ts"></script>

<template>
  <div class="container py-5" style="max-width: 720px">
    <router-link class="small text-decoration-none" :to="{ name: 'login' }">&larr; Zurück zum Login</router-link>

    <h1 class="h3 mt-3 mb-3">Datenschutzerklärung</h1>

    <div class="alert alert-warning small">
      <strong>Platzhalter / Vorlage.</strong> Inhalte vom Verein ausfüllen und rechtlich prüfen lassen.
      Die DSGVO gilt auch für rein internen Vereinsgebrauch.
    </div>

    <h2 class="h6">1. Verantwortlicher</h2>
    <p>[Vereinsname e. V.], [Anschrift], [E-Mail]. [Datenschutzbeauftragte:r, falls benannt.]</p>

    <h2 class="h6">2. Welche Daten wir verarbeiten</h2>
    <ul>
      <li>Konto-/Stammdaten: Benutzername, Anzeigename, Rolle.</li>
      <li>Strichlisten- und Kassendaten: gebuchte Getränke, Beträge, Zeitpunkte, Zahlungen.</li>
      <li>Inventar-/Rechnungsdaten (sofern eingestellt).</li>
      <li>Protokoll-/Audit-Daten: Aktionen mit Zeitstempel, IP-Adresse, ggf. Geräte-/Browser-Angaben.</li>
    </ul>

    <h2 class="h6">3. Zwecke und Rechtsgrundlage</h2>
    <p>
      Verwaltung des Vereinsbetriebs (Strichliste, Kasse, Inventar) im Rahmen der Mitgliedschaft
      (Art. 6 Abs. 1 lit. b DSGVO) sowie berechtigtes Interesse an Abrechnung und Nachvollziehbarkeit/
      Revision (Art. 6 Abs. 1 lit. f DSGVO). [Ggf. Einwilligung nach lit. a für einzelne Funktionen.]
    </p>

    <h2 class="h6">4. Speicherdauer</h2>
    <p>
      [Speicher-/Löschfristen festlegen.] Audit-/Abrechnungsdaten werden zur Nachvollziehbarkeit und zur
      Erfüllung etwaiger Aufbewahrungspflichten aufbewahrt und sind aus diesen Gründen nicht frei löschbar.
    </p>

    <h2 class="h6">5. Empfänger / Hosting</h2>
    <p>
      Die Daten werden bei [Hoster / Serverstandort] gespeichert. Mit dem Hoster besteht ein
      Auftragsverarbeitungsvertrag (Art. 28 DSGVO). Eine Weitergabe an Dritte erfolgt nicht ohne Rechtsgrundlage.
    </p>

    <h2 class="h6">6. Ihre Rechte</h2>
    <p>
      Auskunft, Berichtigung, Löschung, Einschränkung, Datenübertragbarkeit und Widerspruch (Art. 15–21 DSGVO)
      sowie Beschwerde bei einer Aufsichtsbehörde. Kontakt: [E-Mail].
    </p>

    <p class="text-muted small mt-4">Stand: [Datum].</p>
  </div>
</template>
