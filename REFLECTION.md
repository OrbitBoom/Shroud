# Shroud — Learning Reflection

## 1. What I built

Shroud isn’t just an ordinary Ninja game; it’s a really fun and addictive Ninja game with a shrouded secret. The premise is that when people play games, they don’t really shroud their personality, they are the most authentic version of themselves, making games the perfect platform to actually track the player’s authentic personality based on how they play without them even realising or creating bias in the decision. Shroud does this for the 3 pillars of Risk Taking, Adaptability and Fortitude, 3 essential skills to navigate ourselves IRL.

## 2. What you learned:

*concepts, tools or skills you did not have at the start. Be specific (for example, how you structured modules, how you debugged a particular problem, what a library taught you) and link each to something you did in the project.*

I learnt that a simple idea and just a simple thought process of how to implement something isn’t enough to make it work. For example, initially I’d just considered a ranged attack like a shuriken to be considered ‘less risk’, however, that’s not true. Only by actually implementing and testing a lot and getting feedback from other people who aren’t me, I realized that sometimes, using melee attacks isn’t risky but just stupid. A smart player would recognise that and choose to use shurikens and while this increased adaptability, in the older version of this game it would reduce risk taking. Now, even something as simple as shuriken attacking after the enemy has locked on to me also contributes to risk taking.

Also, I’d never built a game this large scale across multiple files and connecting them, documenting using Github, and seeing through the whole project in a timed deadline was new for me.

## 3. How it connects to the course.

*The Explorer Track learning objectives are applying Python beyond the basics, designing a modular structure for a real application, integrating external tools (libraries, frameworks, APIs or services), and testing and debugging systematically. Say where you did or did not meet each.*

I used Python to track how someone played during a level and use that information to choose the next biome. I learnt to organise the code by giving different parts different jobs and connecting them so they would make sense to a 2nd person when going over it on GitHub. As mentioned, I could change how shurikens affected risk taking without changing how they worked in combat. I used pygame-ce to draw the game and handle keyboard and mouse input.

I tested the game myself by playing through different maps multiple times. That’s how I noticed a problem specifically on Mountain Pass. I’d cleared the enemies on the path I chose, but the exit stayed locked until I went back and cleared the other path too, this is where I realised that I need a limit to the amount of enemies I need to kill per level and that can be less than the enemies in the level itself.

## 4. What was hardest, and what you would do differently next time.

The hardest part for me was figuring out how to keep the scoring balanced. At first, I thought that if someone used the same weapon for a whole run, their adaptability would go down. But one of my friends pointed out that dash and sword worked well against almost every enemy. That made me ask myself why I’d expect a player to switch if what they were doing was still working. I realised I had to think about the situations I was putting players in before deciding what their choices meant.

Next time, I’d spend more time on this part early on and ask more people to play and explain their decisions. Their feedback helped me notice assumptions I’d missed when I tested the game myself. I’d balance the game a little better so this issue wouldn’t arise and I’d balance the scoring itself more by making negatives and positives for each pillar planned out better.

## 5. How you used AI tools, if you did, and how you made sure you understood the code.

Honestly, while I’ve made many games, I’d never built something this large in Python before. I kept a mind map of how I wanted Shroud to work, wrote functions myself, and used AI to help me build on them. AI also wrote some repetitive code, wrote automated tests, and helped implement parts I didn’t understand at first, like how the game updates from one moment to the next. To understand that, I followed one action through the code: when I press dash, how does the game move my character, and how does it know when I can dash again?

For the scoring, I played runs where I deliberately stuck to one strategy and compared what I expected with what actually happened. When the two didn’t match, I knew which rule I needed to understand better. I always maintained a mindmap of sorts of how I wanted the logic of the code to work and using that I could communicate with AI better.
