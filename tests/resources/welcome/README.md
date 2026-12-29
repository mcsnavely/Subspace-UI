# Sample welcome screens (mock data)

Four welcome pages for a fictional SubSpace system, **Electric Gypsy**. Names, hours, contact details, announcements, and reaction counts are mock data for demos and testing. The installer does not package anything under `tests/`.

| File | Content |
| --- | --- |
| `01_electric_gypsy_intro.html` | Graphical introduction to Electric Gypsy |
| `02_home_base.html` | Purpose: quick start, detailed guides and roadmap |
| `03_hours_and_help.html` | Hours of operation and bug and feature reporting |
| `04_daily_feed.html` | Newest-first mock posts about work in progress, bug fixes, and community events |

To try them, use **Admin › Edit Welcome** and add each file's HTML as its own entry, in sequence 1–4.

The pages use only the HTML subset that Qt rich text supports (tables and simple inline styles). Glossy banners, orbs, buttons and progress bars are inline `data:` images, because the client cannot render CSS gradients or shadows. `tests/view/test_welcome_image_rendering.py` checks that every page renders through the client's welcome pipeline.
