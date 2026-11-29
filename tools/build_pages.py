"""Generate the inner pages from the About page's shared header and footer.

site/about/index.html is edited by hand and is the source of the shared header and
footer. This script rewrites Care & Services, Visit & Contact, Careers, Privacy,
Accessibility and the 404 page. Only the <head>, the aria-current markers and <main>
differ between pages.

Usage (from the repository root): python3 tools/build_pages.py
"""
import re
from pathlib import Path

SITE = Path("site")
SOURCE = (SITE / "about" / "index.html").read_text(encoding="utf-8")

HEADER = re.search(r"(<body>.*?<main id=\"main\">)", SOURCE, re.S).group(1).replace(' aria-current="page"', "")
FOOTER = re.search(r"(  </main>.*)", SOURCE, re.S).group(1).replace(' aria-current="page"', "")

SWOOSH = ('<svg class="swoosh" viewBox="0 0 96 16" aria-hidden="true" focusable="false">'
          '<path class="swoosh__upper" d="M2 9 C 30 1 62 1 94 6"/>'
          '<path class="swoosh__lower" d="M2 14 C 30 6 62 6 94 11"/></svg>')
ICON = ('viewBox="0 0 24 24" width="28" height="28" aria-hidden="true" focusable="false" fill="none" '
        'stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"')
EMAIL = '<a href="mailto:tdennis@goldenyearsseniorcarellc.com">tdennis@<wbr>goldenyearsseniorcarellc.com</a>'

HEAD = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
{meta}
  <meta name="theme-color" content="#2E4E1C">
  <meta name="color-scheme" content="only light">
  <meta name="darkreader-lock" content="">
  <link rel="icon" href="{p}favicon.ico" sizes="32x32">
  <link rel="apple-touch-icon" href="{p}apple-touch-icon.png">
  <link rel="preload" href="{p}fonts/fraunces-semibold.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="{p}fonts/atkinson-hyperlegible-next-regular.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="{p}css/styles.css">
</head>
"""


def intro(title, extra):
    return f"""    <section class="page-intro" aria-labelledby="page-title">
      <div class="wrap page-intro__inner">
        {SWOOSH}
        <h1 id="page-title">{title}</h1>
        {extra}
      </div>
    </section>
"""


def photo(slug, widths, w, h, alt, caption):
    srcset = ", ".join(f"../images/{slug}-{x}.webp {x}w" for x in widths)
    return f"""        <figure class="space">
          <div class="space__photo">
            <img src="../images/{slug}-800.webp"
                 srcset="{srcset}"
                 sizes="(min-width: 75em) 34rem, (min-width: 56em) 46vw, 100vw" width="{w}" height="{h}" loading="lazy"
                 alt="{alt}">
          </div>
          <figcaption class="caption">{caption}</figcaption>
        </figure>
"""


def stock_photo(slug, w, h, alt, widths=(480, 800, 1200, 1600)):
    """Stock photo or illustration: no caption, so it is never presented as Golden Years residents or staff."""
    srcset = ", ".join(f"../images/{slug}-{x}.webp {x}w" for x in widths)
    return f"""        <div class="space">
          <div class="space__photo">
            <img src="../images/{slug}-800.webp"
                 srcset="{srcset}"
                 sizes="(min-width: 75em) 34rem, (min-width: 56em) 46vw, 100vw" width="{w}" height="{h}" loading="lazy"
                 alt="{alt}">
          </div>
        </div>
"""


def write(path, title, desc, nav, foot, main, prefix="../", canonical=True):
    header, footer = HEADER, FOOTER
    if nav:
        header = header.replace(f'<a href="{nav}">', f'<a href="{nav}" aria-current="page">')
    if foot:
        footer = footer.replace(f'<a href="{foot}">', f'<a href="{foot}" aria-current="page">')
    if prefix == "/":
        header = header.replace('="../', '="/').replace(", ../images", ", /images")
        footer = footer.replace('="../', '="/')
    meta = []
    if desc:
        meta.append(f'  <meta name="description" content="{desc}">')
    if canonical:
        meta.append(f'  <link rel="canonical" href="https://www.goldenyearsseniorcarellc.com/{path.parent.name}/">')
    else:
        meta.append('  <meta name="robots" content="noindex">')
    html = HEAD.format(title=title, meta="\n".join(meta), p=prefix) + header + "\n" + main + footer
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8", newline="\n")
    print(f"wrote {path} ({html.count(chr(10))} lines)")


# ---------- Care & Services ----------
care = intro("Care &amp; Services",
             '<p class="lead">Golden Years offers assisted living with high-quality, licensed, and trained care around the clock.</p>') + f"""
    <section class="section" aria-labelledby="commitment-title">
      <div class="wrap">
        <div class="section-heading section-heading--start">
          {SWOOSH}
          <h2 id="commitment-title">Our Commitment to Residents</h2>
        </div>
        <div class="prose">
          <p>We believe every resident deserves to live in an environment that promotes independence, comfort, security, and personal choice. We follow a resident-centered care approach that recognizes each individual's preferences, values, cultural background, and personal needs. We are committed to:</p>
          <ul class="leaf-list">
            <li>Protecting resident rights and personal dignity.</li>
            <li>Encouraging independence and active participation in daily activities.</li>
            <li>Providing safe and supportive care services.</li>
            <li>Maintaining open communication with residents, families, and healthcare providers.</li>
            <li>Promoting emotional, social, and physical well-being.</li>
          </ul>
        </div>
      </div>
    </section>

    <section class="section" aria-labelledby="services-title">
      <div class="wrap">
        <div class="section-heading section-heading--start">
          {SWOOSH}
          <h2 id="services-title">Services</h2>
        </div>
        <ul class="icon-list">
          <li><svg {ICON}><path d="M7 3v18M4.5 3v5a2.5 2.5 0 0 0 5 0V3M17 21V3c-2.2 1.2-3.5 3.6-3.5 6.5V13H17"/></svg>Meals</li>
          <li><svg {ICON}><path d="M8 3 4 5.5 6 10l2-1v12h8V9l2 1 2-4.5L16 3c-.7 1.6-2.2 2.5-4 2.5S8.7 4.6 8 3z"/></svg>Laundry</li>
          <li><svg {ICON}><path d="M4 20V10.5L12 4l8 6.5V20M9.5 20v-5.5h5V20"/></svg>Housekeeping</li>
          <li><svg {ICON}><circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.6 4.6 6 6M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4"/></svg>Activities</li>
          <li><svg {ICON}><path d="M10.6 3.9a4.8 4.8 0 0 1 6.8 6.8l-6.7 6.7a4.8 4.8 0 0 1-6.8-6.8z"/><path d="M7.2 7.3l6.8 6.8"/></svg>Medication management</li>
        </ul>
      </div>
    </section>

    <div class="section section--last">
      <div class="wrap spaces__grid">
{stock_photo("care-hands", 1600, 1067, "A younger hand gently holding the hand of an older woman")}{stock_photo("care-conversation", 1600, 1000, "A caregiver leaning in to talk with two older women at a table")}      </div>
    </div>
"""
write(SITE / "care-services" / "index.html", "Care &amp; Services | Golden Years Senior Care",
      "Assisted living with meals, laundry, housekeeping, activities, medication management, and trained staff on site 24/7.",
      "../care-services/", "../care-services/", care)

# ---------- Visit & Contact ----------
directions = "https://www.google.com/maps/dir/?api=1&amp;destination=200+S+4th+Street%2C+Linwood%2C+MI+48634"
visit = intro("Visit &amp; Contact", '<p class="lead">Visitors are welcome daily from 8:00 AM to 8:00 PM.</p>') + f"""
    <div class="section">
      <div class="wrap split split--media">
        <dl class="details">
          <div>
            <dt>Address</dt>
            <dd>
              200 S 4th Street, Linwood, MI 48634<br>
              <a class="text-link" href="{directions}" rel="noopener noreferrer">Get directions</a>
            </dd>
          </div>
          <div>
            <dt>Email</dt>
            <dd>{EMAIL}</dd>
          </div>
          <div>
            <dt>Phone</dt>
            <dd>To be added</dd>
          </div>
          <div>
            <dt>Visiting hours</dt>
            <dd>8:00 AM to 8:00 PM</dd>
          </div>
        </dl>
{photo("front-entrance", (480, 800, 1200, 1661), 1661, 947, "The front entrance of the single-story brick building, with a teal awning and a large shade tree", "The front entrance")}      </div>
    </div>

    <section class="section section--last" id="tours" aria-labelledby="tours-title">
      <div class="wrap">
        <div class="panel">
          <h2 id="tours-title">Tours</h2>
          <p>Email us to schedule a tour.</p>
          <a class="btn btn--primary" href="mailto:tdennis@goldenyearsseniorcarellc.com">Schedule a Tour</a>
        </div>
        <p class="notice">Please do not send medical or personal health information by email.</p>
      </div>
    </section>
"""
write(SITE / "visit-contact" / "index.html", "Visit &amp; Contact | Golden Years Senior Care",
      "Visit us at 200 S 4th Street, Linwood, MI 48634. Visitors are welcome daily from 8:00 AM to 8:00 PM. Email us to schedule a tour.",
      "../visit-contact/", "../visit-contact/", visit)

# ---------- Careers ----------
careers = intro("Careers",
                '<p class="lead">Golden Years is hiring caring people to join a team that supports residents 24 hours a day, 7 days a week.</p>') + f"""
    <section class="section section--last" aria-labelledby="apply-title">
      <div class="wrap">
        <div class="section-heading section-heading--start">
          {SWOOSH}
          <h2 id="apply-title">How to apply</h2>
        </div>
        <ul class="icon-list icon-list--stack">
          <li><svg {ICON}><path d="M12 21s-6.5-6.2-6.5-11.2a6.5 6.5 0 0 1 13 0C18.5 14.8 12 21 12 21z"/><circle cx="12" cy="9.8" r="2.3"/></svg>Come in person to 200 S 4th Street, Linwood, MI 48634</li>
          <li><svg {ICON}><path d="M5.5 3.5h3.2l1.8 4.4-2.2 1.4a11 11 0 0 0 5.4 5.4l1.4-2.2 4.4 1.8v3.2a2 2 0 0 1-2 2A16 16 0 0 1 3.5 5.5a2 2 0 0 1 2-2z"/></svg>Call us (phone coming soon)</li>
          <li><svg {ICON}><rect x="3" y="5.5" width="18" height="13" rx="1.5"/><path d="M3.5 6.5 12 13l8.5-6.5"/></svg><span>Email {EMAIL}</span></li>
        </ul>
      </div>
    </section>
"""
write(SITE / "careers" / "index.html", "Careers | Golden Years Senior Care",
      "Golden Years Senior Care is hiring caring people. Apply in person at 200 S 4th Street in Linwood, or by email.",
      "../careers/", "../careers/", careers)

# ---------- Privacy ----------
privacy = intro("Privacy Notice", '<p class="page-meta">Last updated: [launch date]</p>') + f"""
    <div class="section section--last">
      <div class="wrap">
      <div class="prose">
        <h2>The short version</h2>
        <p>This website does not collect personal information. It has no forms, no cookies, and no tracking or analytics.</p>

        <h2>What this website collects</h2>
        <p>We don't collect personal information through this website. There is no online job application, so no applicant information is collected or stored here.</p>

        <h2>Our website host</h2>
        <p>This website is hosted by Cloudflare. Like any web host, Cloudflare processes standard technical data, such as IP addresses, to deliver the website and protect it from attacks. Golden Years Senior Care does not use this data to identify or track visitors. You can read <a href="https://www.cloudflare.com/privacypolicy/" rel="noopener noreferrer">Cloudflare's privacy policy</a>.</p>

        <h2>Links to other websites</h2>
        <p>Our "Get directions" link opens Google Maps, which has its own privacy policy.</p>

        <h2>Email</h2>
        <p>If you email us, your message goes to our email account, not to this website. Please do not send medical or personal health information by email.</p>

        <h2>Changes to this notice</h2>
        <p>If this notice changes, we will update the date at the top of this page.</p>

        <h2>Questions</h2>
        <p>Email {EMAIL}.</p>
      </div>
      </div>
    </div>
"""
write(SITE / "privacy" / "index.html", "Privacy Notice | Golden Years Senior Care",
      "How this website handles your information: no forms, no cookies, and no tracking.",
      None, "../privacy/", privacy)

# ---------- Accessibility ----------
a11y = intro("Accessibility Statement", '<p class="page-meta">Last updated: [launch date]</p>') + f"""
    <div class="section section--last">
      <div class="wrap">
      <div class="prose">
        <p class="lead">Golden Years Senior Care wants everyone to be able to use this website, including older adults and people with disabilities.</p>

        <h2>Our goal</h2>
        <p>We aim to meet the Web Content Accessibility Guidelines (WCAG) 2.2 at Level AA.</p>

        <h2>How this website is designed</h2>
        <ul class="leaf-list">
          <li>Large, easy-to-read text, at least 18 pixels</li>
          <li>Strong color contrast between text and background</li>
          <li>Works with a keyboard alone, with a clear outline showing where you are</li>
          <li>Works with screen readers, with descriptions for every meaningful image</li>
          <li>Pages that resize and reflow when you zoom in</li>
          <li>No flashing or moving content</li>
          <li>Contact information in the same place on every page</li>
        </ul>

        <h2>Tell us about a problem</h2>
        <p>If any part of this website is hard to use, please email us at {EMAIL}. Tell us which page and what went wrong, and we will do our best to help and to fix it.</p>
      </div>
      </div>
    </div>
"""
write(SITE / "accessibility" / "index.html", "Accessibility Statement | Golden Years Senior Care",
      "Our commitment to an accessible website, and how to tell us about any problem you find.",
      None, "../accessibility/", a11y)

# ---------- 404: served at any missing URL, so every path is root-absolute ----------
not_found = f"""    <section class="page-intro section--last" aria-labelledby="page-title">
      <div class="wrap page-intro__inner">
        {SWOOSH}
        <h1 id="page-title">Page not found</h1>
        <p class="lead">Sorry, we can't find that page. It may have moved, or the address may have a typo.</p>
        <p>Here are some good places to start:</p>
        <ul class="link-list">
          <li><a href="/">Home</a></li>
          <li><a href="/care-services/">Care &amp; Services</a></li>
          <li><a href="/visit-contact/">Visit &amp; Contact</a></li>
        </ul>
        <p>You can also email us at {EMAIL}.</p>
      </div>
    </section>
"""
write(SITE / "404.html", "Page Not Found | Golden Years Senior Care", None, None, None, not_found,
      prefix="/", canonical=False)
