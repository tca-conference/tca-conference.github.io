# TCA – Conference on Theoretical and Computational Algebra

Source of https://tca-conference.org

- `data/series.yml` and `data/editions/YYYY.yml`: the content (one file per edition).
- `build.py`: generates the static site into `public/` (`python3 -I build.py`, needs PyYAML).
- `assets/`: stylesheet, one small script and the icon. No third-party requests.
- `.github/workflows/pages.yml`: builds and publishes the site on every push to `main`. Actions and
  PyYAML are pinned (commit SHA, hash); `.github/dependabot.yml` proposes updates every quarter.
- `build.py` stops the publication if a page has a plain-text e-mail address, an IBAN, a link that
  is not https, a resource from another site, or an inline script.

This repository is public and its history is permanent. Never commit bank details,
registration data, participant e-mail addresses, tokens or keys, or the names of invited
speakers who have not yet been announced by the organisers.
