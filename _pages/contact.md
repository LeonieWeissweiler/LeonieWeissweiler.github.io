---
layout: default
title: Contact
description: Contact details for Leonie Weissweiler at Leipzig University.
permalink: /contact/
---

{% include page-styles.html %}

<style>
  /* Same two-column shape as the LION Lab contact page, with this site's
     palette and label font. The lab version hardcodes its colours and sets
     the labels in Lora; here they go through the theme variables and use
     --lion-caps-font, so the page matches /news and the section labels
     elsewhere on this site. */
  .contact-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 4rem;
  }

  .contact-block h2 {
    font-family: var(--lion-heading-font);
    font-size: 1.3rem;
    font-weight: 400;          /* only a 400 cut of Bespoke Slab is bundled */
    color: var(--lion-ink);
    margin: 0 0 1.25rem;
  }

  .contact-detail {
    font-family: 'Lora', Georgia, serif;
    font-size: 0.9rem;
    color: var(--lion-body);
    line-height: 2;            /* airier than prose — these are stacked lines */
    margin: 0;
  }

  /* Matches the link idiom used in .lion-prose. The lab site underlines these
     in a pale tint of its own accent; the equivalent tint here is the cream
     border colour, which would all but vanish on the cream page. */
  .contact-detail a {
    color: var(--lion-dark);
    text-decoration: none;
    border-bottom: 1px solid var(--lion-dark);
    transition: opacity 0.2s;
  }

  .contact-detail a:hover { opacity: 0.7; }

  .contact-label {
    font-family: var(--lion-caps-font, Georgia, serif);
    font-size: 0.7rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--lion-faint);
    margin: 1.25rem 0 0.15rem;
  }

  @media (max-width: 700px) {
    .contact-grid {
      grid-template-columns: 1fr;
      gap: 3rem;
    }
  }
</style>

<div class="lion-page">

  <div class="lion-page-header">
    <h1>Contact</h1>
    <div class="lion-page-rule"></div>
  </div>

  <div class="contact-grid">

    <div class="contact-block">
      <h2>Office</h2>
      <p class="contact-detail">
        <!-- German rather than "Leipzig University": the rest of the block is
             German so that post actually arrives, and a lone English line at
             the top of a German address reads as a mistake. -->
        Universität Leipzig<br>
        Fakultät für Mathematik und Informatik<br>
        Institut für Informatik<br>
        Augustusplatz 10<br>
        04109 Leipzig<br>
        Room P816
      </p>
      <p class="contact-label">Phone</p>
      <p class="contact-detail">+49 341 97 32382</p>
      <p class="contact-label">Email</p>
      <p class="contact-detail"><a href="mailto:leonie.weissweiler@uni-leipzig.de">leonie.weissweiler@uni-leipzig.de</a></p>
    </div>

    <div class="contact-block">
      <h2>Secretary</h2>
      <p class="contact-detail">
        Petra Gamrath<br>
        Room P825
      </p>
      <p class="contact-label">Phone</p>
      <p class="contact-detail">+49 341 9732230</p>
      <p class="contact-label">Email</p>
      <p class="contact-detail"><a href="mailto:petra.gamrath@uni-leipzig.de">petra.gamrath@uni-leipzig.de</a></p>
    </div>

  </div>

</div>
