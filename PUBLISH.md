# Publishing on openwebui.com (browser step)

Needs a person: sign in at https://openwebui.com with **Continue with GitHub** (the owner's GitHub account),
then share the Tool. The site's form is behind sign-in, so the exact field set was not seen; these are
the values to use for the fields it shows.

- **Type:** Tool
- **Title / Name:** `Grades.com Reviews`
- **ID / slug (if asked):** `grades_reviews`
- **Description:** `Read your Google reviews and reviews from other sites in Grades.com, get review totals, draft replies and send review requests (each one confirmed by you) from an Open WebUI chat.`
- **Content / Code:** paste the whole file
  `C:\Users\mike\Claude-Files\grades.com\open-webui-grades\grades_reviews.py`
  (same file: https://github.com/smart-sites/open-webui-grades/blob/main/grades_reviews.py ;
  raw: https://raw.githubusercontent.com/smart-sites/open-webui-grades/main/grades_reviews.py)
- **Tags (if asked):** `reviews`, `google reviews`, `grades.com`, `review management`, `customer feedback`
- **Image (optional):** the Grades.com logo
- **Source / repository link (if asked):** `https://github.com/smart-sites/open-webui-grades`

Alternative route if the site only offers "share from my instance": create the Tool in any Open WebUI
instance (Workspace > Tools > +, paste the file, Save with ID `grades_reviews`), then use the Tool's
Share > "Share to Open WebUI Community" button and fill the same values.

Do not paste an API key anywhere in the form; the published code has an empty key.

## New versions

Bump `version:` in the file header, push to GitHub, then update the listing with the new file contents.
