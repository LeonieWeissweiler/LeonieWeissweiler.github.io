#!/usr/bin/env python3
"""Update _data/publications.yml from Leonie Weissweiler's Google Scholar profile.

Usage:  python3 bin/update_publications.py [--profile <id>] [--refetch]

The profile listing gives title / authors / venue / year, but abbreviates
authors to initials ("W Scivetti") and truncates long lists and venues with
an ellipsis. The full names and the paper link live only on the per-paper
detail page.

Those detail pages are, as of November 2026, behind Google's bot check: they
answer 200 with a "Verifying..." interstitial instead of the citation. So the
listing alone can no longer produce a good entry, and this script is additive
rather than regenerating from scratch:

  * entries already in the YAML keep their authors and link, because what the
    listing has to say about them is strictly worse than what is on file;
  * only titles not yet in the YAML are looked up, so a working detail page is
    needed once per paper rather than once per run;
  * if that lookup is blocked, the new entry is still written from the listing
    and the script exits non-zero naming it, so it is obvious which entries
    need their authors and URL completed by hand.

That means hand-edits to the YAML survive, unlike earlier versions of this
script. --refetch opts out of all of it and rebuilds every entry from Scholar,
which is only useful from a connection the detail pages answer properly.
"""
import argparse
import html
import os
import re
import sys
import time
import urllib.error
import urllib.request

PROFILE = "o4fK4n4AAAAJ"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "_data", "publications.yml")


class Blocked(RuntimeError):
    pass


def fetch(url, tries=3):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                       "Accept-Language": "en-US,en;q=0.9"})
            body = urllib.request.urlopen(req, timeout=45).read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 403):
                raise Blocked(f"Scholar returned HTTP {e.code} — this IP is rate-limited.")
            raise
        if "gs_captcha" in body or "/sorry/" in body:
            raise Blocked("Scholar served a CAPTCHA — this IP is rate-limited.")
        # The bot check answers 200 with an interstitial rather than an error,
        # so it has to be recognised by content or it reads as a valid page
        # with no citation on it.
        if "<title>Verifying..." in body or "sg_fe=scife" in body:
            raise Blocked("Scholar served its 'Verifying...' bot check "
                          "instead of the page.")
        if body.strip():
            return body
        time.sleep(2 + attempt * 3)
    raise Blocked("Scholar returned an empty response three times.")


def text(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).replace("\xa0", " ").strip()


def scrape_profile(user):
    """Yield one dict per article on the profile, walking the 100-per-page listing."""
    entries, start = [], 0
    while True:
        page = fetch(f"https://scholar.google.com/citations?user={user}&hl=en"
                     f"&cstart={start}&pagesize=100&sortby=pubdate")
        # attribute order inside the <a> is not guaranteed, so capture the whole
        # attribute blob and pull href out of it separately
        rows = re.findall(
            r'<tr class="gsc_a_tr">.*?<a ([^>]*class="gsc_a_at"[^>]*)>(.*?)</a>'
            r'.*?<div class="gs_gray">(.*?)</div>\s*<div class="gs_gray">(.*?)</div>'
            r'.*?<span class="gsc_a_h[^"]*">(\d{4}|)</span>', page, re.S)
        if not rows:
            break
        for attrs, title, authors, venue, year in rows:
            href = re.search(r'href="([^"]*)"', attrs)
            entries.append({
                "detail": "https://scholar.google.com" + html.unescape(href.group(1)) if href else "",
                "title": text(title),
                "authors": text(authors),
                # the listing repeats the year at the end of the venue line
                "venue": re.sub(r",?\s*\d{4}\s*$", "", text(venue)).strip(" ,"),
                "year": year,
            })
        if len(rows) < 100:
            break
        start += 100
    if not entries:
        raise Blocked("Parsed zero articles — Scholar's markup may have changed.")
    return entries


def enrich(entry):
    """Pull full author names, a link, and (if needed) the venue from the detail page.

    The listing abbreviates authors to initials and truncates long lists, so the
    detail page is the only place to get a consistent full-name list. The venue
    on the listing is the nicer, hand-curated one ("... (EMNLP)"), so keep that
    unless Scholar truncated it with an ellipsis.
    """
    page = fetch(entry["detail"])
    fields = re.findall(r'<div class="gsc_oci_field">(.*?)</div>\s*'
                        r'<div class="gsc_oci_value">(.*?)</div>', page, re.S)
    info = {text(k).lower(): text(v) for k, v in fields}

    # A citation page always carries these field/value rows. None of them means
    # this is not a citation page, whatever it answered — treat that as blocked
    # rather than quietly leaving the entry with the listing's initials.
    if not info:
        raise Blocked("Detail page carried no citation fields — Scholar is "
                      "either blocking this request or has changed its markup.")

    if info.get("authors"):
        entry["authors"] = info["authors"]
    if "…" in entry["venue"] or "..." in entry["venue"]:
        for key in ("journal", "conference", "book", "source", "publisher"):
            if info.get(key):
                entry["venue"] = info[key]
                break
    link = re.search(r'<a [^>]*class="gsc_oci_title_link"[^>]*href="([^"]+)"', page)
    if link:
        entry["url"] = html.unescape(link.group(1))


def load_existing(path):
    """Parse the YAML this script writes, keyed by normalised title.

    Deliberately a small line reader rather than PyYAML: the file's shape is
    fixed and this script has to run with nothing installed.
    """
    if not os.path.exists(path):
        return {}
    out, cur = {}, None
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r'- (\w+): "(.*)"\s*$', line) or \
                re.match(r'  (\w+): "(.*)"\s*$', line)
            if not m:
                continue
            key, val = m.group(1), m.group(2).replace('\\"', '"').replace("\\\\", "\\")
            if line.startswith("- "):
                cur = {key: val}
                out[norm_title(val)] = cur
            elif cur is not None:
                cur[key] = val
    return out


def norm_title(s):
    """Match titles across runs despite punctuation or capitalisation drift."""
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def dedupe(entries):
    """Collapse rows that are the same paper listed twice on the profile.

    A profile can carry one paper under two records — BLiMPPI appears as both
    "arXiv preprint arXiv:2610.13607" and "arXiv e-prints, arXiv: 2610.13607".
    One YAML entry per row then publishes the paper twice, which is what this
    script did before the check existed.

    The first row wins because the listing is sorted newest-first; later rows
    only fill in fields the first one left empty.
    """
    kept, seen, dropped = [], {}, []
    for e in entries:
        key = norm_title(e["title"])
        first = seen.get(key)
        if first is not None:
            for field in ("authors", "venue", "year", "url"):
                if not first.get(field) and e.get(field):
                    first[field] = e[field]
            dropped.append(f"{e['title'][:55]}  ({e.get('venue', '')})")
            continue
        seen[key] = e
        kept.append(e)
    return kept, dropped


def carry_over(entry, prev):
    """Keep what is on file. Returns a note if the listing disagrees on venue.

    Authors, venue and url are never overwritten: the listing abbreviates
    authors, cuts long venues with an ellipsis, and has no link at all, so it
    has nothing to contribute to an entry that already exists. Letting it win
    on venue "because that one was not truncated" is what overwrote a curated
    venue with Scholar's raw "arXiv preprint arXiv:..." string.

    The year is the one field the listing is authoritative on, so it is taken.
    A venue that has genuinely changed — a preprint reaching its venue — is
    reported rather than applied, because only a human can tell that from
    Scholar restating the same thing in uglier words.
    """
    listed_venue = entry.get("venue", "")
    stored_venue = prev.get("venue", "")
    entry["authors"] = prev.get("authors", entry["authors"])
    entry["venue"] = stored_venue or listed_venue
    if prev.get("url"):
        entry["url"] = prev["url"]
    entry["year"] = entry.get("year") or prev.get("year", "")

    truncated = "…" in listed_venue or "..." in listed_venue
    if listed_venue and stored_venue and not truncated and listed_venue != stored_venue:
        return f"{entry['title'][:55]}\n        on file: {stored_venue}\n        Scholar: {listed_venue}"
    return None


def yaml_quote(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def render(entries):
    lines = [
        "# Updated from Google Scholar by bin/update_publications.py.",
        "#",
        "# Hand-edits to authors, venue and url are kept: the script only adds",
        "# papers it has not seen, because Scholar's listing knows authors as",
        "# initials and has no link. Fix anything wrong here and it will stick.",
        "#",
        "# Source: https://scholar.google.com/citations?user=" + PROFILE,
        f"# Last updated: {time.strftime('%Y-%m-%d')}",
        "",
    ]
    for e in entries:
        lines.append(f"- title: {yaml_quote(e['title'])}")
        lines.append(f"  authors: {yaml_quote(e['authors'])}")
        lines.append(f"  venue: {yaml_quote(e['venue'])}")
        lines.append(f"  year: {yaml_quote(e['year'])}")
        if e.get("url"):
            lines.append(f"  url: {yaml_quote(e['url'])}")
        lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default=PROFILE)
    ap.add_argument("--refetch", action="store_true",
                    help="rebuild every entry from Scholar instead of keeping "
                         "what is on file (needs working detail pages)")
    args = ap.parse_args()

    existing = {} if args.refetch else load_existing(OUT)

    try:
        entries = scrape_profile(args.profile)
    except Blocked as exc:
        print(f"ERROR: {exc}\n"
              f"       {OUT} left unchanged. Re-run from a residential connection.",
              file=sys.stderr)
        return 1

    entries, duplicates = dedupe(entries)

    new = [e for e in entries if norm_title(e["title"]) not in existing]
    print(f"{len(entries)} publications on the profile, {len(new)} not yet on file",
          file=sys.stderr)
    if duplicates:
        print(f"  {len(duplicates)} duplicate row(s) on the profile, collapsed:",
              file=sys.stderr)
        for d in duplicates:
            print(f"    - {d}", file=sys.stderr)

    incomplete, drift, blocked = [], [], None
    for e in entries:
        prev = existing.get(norm_title(e["title"]))
        if prev:
            note = carry_over(e, prev)
            if note:
                drift.append(note)
            continue
        if blocked:                      # stop hammering once it has said no
            incomplete.append(e["title"])
            continue
        print(f"  new: {e['title'][:70]}", file=sys.stderr)
        try:
            enrich(e)
        except Blocked as exc:
            blocked = exc
            incomplete.append(e["title"])
            continue
        time.sleep(3)

    # newest first; entries without a year (preprints) sort to the top
    entries.sort(key=lambda e: e["year"] or "9999", reverse=True)
    for e in entries:
        e.pop("detail", None)

    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render(entries))
    print(f"wrote {OUT} ({len(entries)} entries)", file=sys.stderr)

    if drift:
        print(f"\nNOTE: Scholar lists a different venue for "
              f"{len(drift)} entr{'y' if len(drift) == 1 else 'ies'}. Kept what is "
              f"on file; edit the YAML if Scholar is right:", file=sys.stderr)
        for d in drift:
            print(f"    - {d}", file=sys.stderr)

    if incomplete:
        print(f"\nWARNING: {blocked}\n"
              f"  {len(incomplete)} new entr{'y' if len(incomplete) == 1 else 'ies'} "
              f"went in with the listing's abbreviated authors and no link.\n"
              f"  Fill in authors and url by hand — they will be kept from now on:",
              file=sys.stderr)
        for t in incomplete:
            print(f"    - {t}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
