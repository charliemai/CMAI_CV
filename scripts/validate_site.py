"""Small, dependency-light regression checks for the public CV site."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def fail(message: str, failures: list[str]) -> None:
    failures.append(message)


def main() -> int:
    failures: list[str] = []
    source_paths = [
        *sorted((ROOT / "src").rglob("*.astro")),
        *sorted((ROOT / "src").rglob("*.ts")),
        *sorted((ROOT / "src").rglob("*.js")),
        ROOT / "vercel.json",
    ]
    source = "\n".join(read_text(path) for path in source_paths if path.exists())

    required = {
        "recruiter-first title": "Cloud, DevOps & Production Reliability Engineer",
        "current role": "National Broadband Ireland",
        "former CloudFront expertise": "CloudFront SME",
        "UCD canonical title": "MSc in Computer Science (Negotiated Learning)",
        "UCD pathway wording": "AI-focused pathway",
        "experience proof": "17+",
        "public impact proof": "440k+",
        "AWS support proof": "457",
        "natural AWS ranking wording": "Ranked #1 for customer satisfaction",
        "natural AWS case wording": "Resolved 457 complex AWS support cases",
        "permanent redirect config": '"permanent": true',
    }
    for label, needle in required.items():
        if needle not in source:
            fail(f"missing {label}: {needle}", failures)

    forbidden = {
        "mobile number": "0874614368",
        "stale duration": "16 years",
        "encoding artefact": "-- IT professional",
        "old positioning": "living portfolio",
        "old positioning 2": "growth log",
        "stale career duration": "15+ years",
        "incorrect UCD title": "MSc in Computer Science (Negotiated Learning), Artificial Intelligence",
        "unscoped AWS ranking": "AWS #1",
        "awkward Top 1 wording": "Top 1",
        "awkward support wording": "support resolves",
        "fake earlier employer": "at Earlier engineering and technical leadership",
        "old earlier-career heading": "Earlier engineering and technical leadership",
        "AI-first navigation": "Cloud / DevOps / AI",
        "placeholder link": 'href="#"',
    }
    source_lower = source.casefold()
    for label, needle in forbidden.items():
        if needle.casefold() in source_lower:
            fail(f"forbidden {label}: {needle}", failures)

    redirect_config = read_text(ROOT / "vercel.json")
    for source_path, destination in {
        "/cv.pdf": "/cv/",
        "/insights": "/writing/",
        "/blog/": "/writing/",
        "/blog/tag/Learning": "/learning/",
        "/services/": "/projects/",
        "/projects/rag-troubleshooting-gpt-assistant": "/projects/rag-troubleshooting-assistant/",
        "/blog/self-evolving-ai-agents-my-vision-and-challenges": "/lab/",
        "/blog/ul-ai-certificate-what-i-learned-and-how-it-changed-my-builds": "/learning/",
    }.items():
        if f'"source": "{source_path}"' not in redirect_config or f'"destination": "{destination}"' not in redirect_config:
            fail(f"missing redirect {source_path} -> {destination}", failures)

    dist = ROOT / "dist"
    built_routes = [
        "index.html",
        "cv/index.html",
        "projects/index.html",
        "projects/rag-troubleshooting-assistant/index.html",
        "projects/parking-reporter/index.html",
        "projects/vouchgether/index.html",
        "writing/index.html",
        "lab/index.html",
        "learning/index.html",
        "404.html",
    ]
    for route in built_routes:
        if not (dist / route).exists():
            fail(f"missing built route: {route}", failures)

    if dist.exists():
        built_source = "\n".join(
            read_text(path)
            for path in sorted(dist.rglob("*.html"))
            if path.exists()
        )
        if "<h1" not in built_source:
            fail("built HTML has no h1", failures)
        if "0874614368" in built_source:
            fail("mobile number leaked into built HTML", failures)
        if "href=\"#\"" in built_source:
            fail("placeholder link leaked into built HTML", failures)
        for route in built_routes:
            route_html_path = dist / route
            if not route_html_path.exists():
                continue
            route_html = read_text(route_html_path)
            if len(re.findall(r"<h1\b", route_html)) != 1:
                fail(f"{route} must have exactly one logical h1", failures)
        if re.search(r"<div[^>]*class=\"tag-list", built_source):
            fail("tag lists must use semantic ul elements", failures)
        if len(re.findall(r"<ul[^>]*class=\"tag-list", built_source)) < 10:
            fail("semantic tag-list coverage is incomplete", failures)
        if "technical-artefact" not in built_source or "flow-diagram" not in built_source:
            fail("flagship project artefacts are missing from built HTML", failures)
        if "MSc in Computer Science (Negotiated Learning), Artificial Intelligence" in built_source:
            fail("incorrect UCD title leaked into built HTML", failures)
        if "MSc in Computer Science (Negotiated Learning)" not in built_source:
            fail("canonical UCD title missing from built HTML", failures)
        if '<link rel="canonical" href="https://cv.cmai.ai/"' not in built_source:
            fail("homepage canonical URL is missing", failures)
        if not (dist / "sitemap-index.xml").exists():
            fail("generated sitemap is missing", failures)
        if not (dist / "robots.txt").exists():
            fail("robots.txt is missing from the built site", failures)
        for raw_json in re.findall(r'<script type="application/ld\+json">(.*?)</script>', built_source, flags=re.DOTALL):
            try:
                schema = json.loads(raw_json)
            except json.JSONDecodeError as error:
                fail(f"invalid JSON-LD: {error}", failures)
                continue
            if schema.get("@type") != "Person":
                fail("Person JSON-LD is missing", failures)
            if "0874614368" in raw_json:
                fail("phone number leaked into JSON-LD", failures)

        for asset in sorted(set(re.findall(r'(?:src|href)="(/[^"#?]+\.(?:svg|JPG|jpg|png|pdf))', built_source))):
            if not (ROOT / "public" / asset.lstrip("/")).exists():
                fail(f"broken local asset: {asset}", failures)

    badge_card = re.compile(
        r'<(?:a|div) class="certification-badge"[^>]*>\s*<img src="/(certifications/[^"]+\.png)"'
    )
    badge_link = re.compile(
        r'<a class="certification-badge" href="https://(?:www\.credly\.com/badges/[0-9a-f-]{36}/public_url'
        r'|www\.peoplecert\.org/public-profile\?ed=[A-Za-z0-9_-]+)"'
        r' target="_blank" rel="noopener noreferrer"[^>]*>\s*<img src="/(certifications/[^"]+\.png)"'
    )
    badge_order = [
        "certifications/aws-generative-ai-developer-professional.png",
        "certifications/aws-ai-practitioner.png",
        "certifications/aws-ai-practitioner-early-adopter.png",
        "certifications/aws-solutions-architect-associate.png",
        "certifications/prince2-project-management-foundation.png",
        "certifications/snaplogic-integrator-training.png",
        "certifications/oracle-java-ee-5-web-services-developer.png",
        "certifications/oracle-java-ee-5-business-component-developer.png",
        "certifications/sun-certified-java-programmer.png",
        "certifications/sun-certified-web-component-developer.png",
        "certifications/android-atc-certified-application-developer.png",
        "certifications/u-start-silver-medal-illustration.png",
    ]
    thumbnail_links = []
    home_page = dist / "index.html"
    if home_page.exists():
        hero = read_text(home_page).split('class="section metrics-section"', 1)[0]
        thumbnail_links = re.findall(
            r'<a href="/cv/#([a-z0-9-]+)" aria-label="[^"]+">\s*'
            r'<img src="/(certifications/[^"]+\.png)"[^>]*>\s*</a>',
            hero,
        )
        if (
            'id="home-certifications-title"' not in hero
            or badge_card.findall(hero) != badge_order[:1]
            or badge_link.findall(hero) != badge_order[:1]
            or [asset for _, asset in thumbnail_links] != badge_order[1:]
        ):
            fail("the homepage must show one featured badge and ordered image-only CV links", failures)

    cv_page = dist / "cv" / "index.html"
    if cv_page.exists():
        cv_html = read_text(cv_page)
        intro = cv_html.split('class="cv-layout"', 1)[0]
        cv_targets = dict(re.findall(
            r'<li id="([a-z0-9-]+)">\s*<(?:a|div) class="certification-badge"[^>]*>\s*'
            r'<img src="/(certifications/[^"]+\.png)"',
            intro,
        ))
        if (
            'id="certifications-title"' not in intro
            or badge_card.findall(intro) != badge_order
            or badge_link.findall(intro) != badge_order[:8]
        ):
            fail("the built CV must feature the ordered Credly badges above its main content", failures)
        if any(cv_targets.get(target) != asset for target, asset in thumbnail_links):
            fail("a homepage thumbnail does not open its matching certification on the CV", failures)
    for badge in badge_order:
        if not (dist / badge).is_file():
            fail(f"badge image missing from the built site: {badge}", failures)

    if (ROOT / "public" / "cv.pdf").exists() or (dist / "cv.pdf").exists():
        fail("the former CV PDF must not be published", failures)
    if dist.exists() and 'href="/cv.pdf"' in built_source:
        fail("CV PDF download link leaked into built HTML", failures)

    if failures:
        print("VALIDATION FAILED")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print("VALIDATION PASSED")
    print(f"- source assertions: {len(required)} required / {len(forbidden)} forbidden")
    print(f"- built routes: {len(built_routes)}")
    print("- homepage and CV certification, and former PDF route")
    return 0


if __name__ == "__main__":
    sys.exit(main())
