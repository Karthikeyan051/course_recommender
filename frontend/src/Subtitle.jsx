import { motion } from 'motion/react'
import React from 'react'
import './Subtitle.css'

export default function Subtitle() {
  const text1 = "Powered by TF-IDF + KNN with Bayesian popularity scoring."
  const text2 = "Type anything — skills, topics, goals."
  
  const containerVariants = {
    hidden: { opacity: 0 },
    visible: {
      opacity: 1,
      transition: {
        staggerChildren: 0.03,
        delayChildren: 0.5,
      }
    }
  }

  const letterVariants = {
    hidden: { opacity: 0, y: 10 },
    visible: { opacity: 1, y: 0 }
  }

  return (
    <motion.div 
      className="hero-subtitle-container"
      variants={containerVariants}
      initial="hidden"
      animate="visible"
    >
      <div className="subtitle-line">
        {text1.split("").map((char, index) => (
          <motion.span key={`text1-${index}`} variants={letterVariants} className={char === " " ? "space-char" : ""}>
            {char === " " ? "\u00A0" : char}
          </motion.span>
        ))}
      </div>
      <div className="subtitle-line">
        {text2.split("").map((char, index) => (
          <motion.span key={`text2-${index}`} variants={letterVariants} className={char === " " ? "space-char" : ""}>
            {char === " " ? "\u00A0" : char}
          </motion.span>
        ))}
      </div>
    </motion.div>
  )
}
