# CourseIQ Frontend

React + Vite island bundle mounted inside the Flask Jinja templates (`templates/*.html`).

The built assets output directly to `../static/dist/`:
- `bundle.js` — interactive UI islands (rotating hero text, animated subtitle, pixel background, lazy-loaded ModelReport bento dashboard)
- `main.css` & `ModelReport.css` — component styles

## Commands

```bash
npm install
npm run build   # builds into ../static/dist/
npm run dev     # Vite dev server
npm run lint    # run ESLint
```
