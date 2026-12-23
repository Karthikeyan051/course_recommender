import React from 'react'
import { createRoot } from 'react-dom/client'
import RotatingText from './RotatingText.jsx'
import './RotatingText.css'
import Subtitle from './Subtitle.jsx'
import PixelBackground from './PixelBackground.jsx'

const rotatingTextContainer = document.getElementById('hero-rotating-text-root')
if (rotatingTextContainer) {
  const root = createRoot(rotatingTextContainer)
  root.render(
    <React.StrictMode>
      <RotatingText
        texts={['Dream Career', 'Next Big Skill', 'True Potential', 'Learning Path']}
        mainClassName="rotating-text-main"
        staggerFrom="last"
        initial={{ y: "100%" }}
        animate={{ y: 0 }}
        exit={{ y: "-120%" }}
        staggerDuration={0.025}
        splitLevelClassName="rotating-overflow-hidden"
        transition={{ type: "spring", damping: 30, stiffness: 400 }}
        rotationInterval={2500}
      />
    </React.StrictMode>
  )
}

const subtitleContainer = document.getElementById('hero-subtitle-root')
if (subtitleContainer) {
  const root = createRoot(subtitleContainer)
  root.render(
    <React.StrictMode>
      <Subtitle />
    </React.StrictMode>
  )
}

const pixelRoots = document.querySelectorAll('.pixel-background-root')
pixelRoots.forEach(rootEl => {
  const root = createRoot(rootEl)
  root.render(
    <React.StrictMode>
      <PixelBackground />
    </React.StrictMode>
  )
})

// Mount ModelReport on the report page
const reportRoot = document.getElementById('report-bento-root')
if (reportRoot) {
  import('./ModelReport.jsx').then(({ default: ModelReport }) => {
    const root = createRoot(reportRoot)
    root.render(
      <React.StrictMode>
        <ModelReport />
      </React.StrictMode>
    )
  })
}
