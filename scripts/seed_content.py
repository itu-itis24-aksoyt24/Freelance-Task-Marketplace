"""Fictional briefs and people used only by the local M4 generator."""

NAMES = "Ada Bora Ceren Demir Elif Eren İpek Selim Derya Ekin Burak Su Melis Sarp İrem Can Pelin Ali Beril İlker Zeynep Kaya Arda Mina Naz".split()
SURNAMES = "Kurt Yıldız Arslan Çelik Öztürk Özdemir Şen Polat Koç Güler".split()

# Each service has three skills, a starting price and five distinct project types.
SERVICES = [
    ("Translation", ["Turkish", "English", "Localization"], 900,
     ["Translate an exhibition guide", "Localize a booking form", "Edit bilingual labels", "Translate a press kit", "Review English subtitles"],
     "Use natural English, retain the original layout and include a short glossary for recurring terms."),
    ("Graphic Design", ["Illustration", "Brand design", "Figma"], 1500,
     ["Design a visual identity", "Draw a city poster", "Create a logo system", "Illustrate a postcard series", "Design a launch banner"],
     "Supply editable source artwork, a print PDF and a web preview using the supplied palette."),
    ("Web Development", ["HTML", "CSS", "JavaScript"], 3200,
     ["Build a portfolio site", "Create a booking page", "Implement a landing page", "Improve mobile navigation", "Build a product gallery"],
     "Build a responsive implementation with accessible controls. Include the source and short setup instructions."),
    ("Data Analysis", ["Python", "SQL", "Spreadsheets"], 1800,
     ["Analyze a customer survey", "Clean a product catalog", "Chart monthly attendance", "Build a sales dashboard", "Summarize visitor trends"],
     "Clean the anonymized CSV, document the assumptions and share a reproducible workbook with three charts."),
    ("Writing & Editing", ["Copywriting", "Proofreading", "Editing"], 850,
     ["Edit an annual report", "Write six product stories", "Proofread a newsletter", "Draft an event guide", "Rewrite a homepage"],
     "Follow the style guide, keep names and dates unchanged and return a clean copy with tracked edits."),
    ("Video & Audio", ["Audio mixing", "Video editing", "Subtitles"], 2100,
     ["Cut a short trailer", "Edit an interview", "Mix a podcast episode", "Caption a short film", "Produce a highlight reel"],
     "Use the supplied recordings. Deliver a full-quality master, a web preview and a list of edits."),
    ("UI & UX", ["Prototyping", "Wireframes", "Usability testing"], 2600,
     ["Prototype a checkout", "Design a signup flow", "Audit an account page", "Map a booking journey", "Redesign a mobile dashboard"],
     "Show the main user journey and empty states. Supply annotated screens and a clickable prototype."),
    ("Marketing", ["Campaign planning", "SEO", "Social media"], 1300,
     ["Plan a product launch", "Map search keywords", "Draft a content calendar", "Audit social channels", "Prepare an email campaign"],
     "Identify the audience, outline a two-week plan and define how each outcome will be measured."),
    ("Photography", ["Portraits", "Retouching", "Lightroom"], 2400,
     ["Retouch product photos", "Edit a portrait series", "Select event images", "Color grade an archive", "Prepare a photo essay"],
     "Provide full-resolution exports and a contact sheet with the original filenames intact."),
    ("Presentation Design", ["Data visualization", "Keynote", "Typography"], 1400,
     ["Design an investor deck", "Refresh a training deck", "Create workshop slides", "Polish a research talk", "Lay out a keynote"],
     "Prepare ten editable slides with consistent spacing, legible charts and notes for the presenter."),
]

STUDIOS = [
    "Mavi Press", "Cedar Studio", "Kıyı Collective", "Paper Kite", "Oda Ceramics", "Atlas Books",
    "West Pier", "Juniper Lab", "Terra Foods", "Rota Arts", "Mosaic Theater", "Dune Coffee",
    "Vera Music", "Lale Atelier", "Studio Olive", "Morning Tide", "Port Editions", "Moda Works",
    "Linen & Ink", "Blue Oak", "Kuzey Design", "Hilltop Museum", "Harbor House", "Palm Studio",
    "Kare Design", "Greenline", "Studio Ege", "Horizon Radio", "Yelken Media", "Orchard Press",
]

FEATURED = [
    (0, "Translate a museum brochure", "Translate a 900-word visitor guide from Turkish into English. Keep the tone warm and the layout print-ready.", 1500),
    (1, "Design a coffee shop brand kit", "Develop a logo, color palette and packaging mockup for a new specialty coffee shop in Kadıköy.", 4800),
    (2, "Build a responsive portfolio site", "Turn a photographer’s Figma file into a fast portfolio with a responsive gallery and contact form.", 7200),
    (3, "Visualize city bike usage", "Analyze six months of bike trips and create a dashboard comparing weekday and weekend traffic.", 3600),
    (4, "Edit a travel newsletter", "Review three short stories from the Aegean coast for clarity, tone and consistency.", 1250),
    (5, "Mix a documentary podcast", "Clean up two interview tracks and mix a 25-minute episode with the supplied music.", 2900),
    (6, "Prototype a ticket booking flow", "Create an interactive mobile prototype from seat selection to ticket confirmation.", 5400),
    (7, "Plan a bookstore launch", "Prepare a two-week social campaign for an independent shop opening in Beşiktaş.", 2100),
]

MESSAGES = [
    "I can share a first draft halfway through and include one round of revisions.",
    "I’ll start with a short outline and send the editable source with the final version.",
    "My portfolio includes similar work. I can send a sample before we settle on the direction.",
    "I’ll check the supplied materials today and provide a review copy before delivery.",
    "I can work to your schedule and include a handover note explaining the main choices.",
]