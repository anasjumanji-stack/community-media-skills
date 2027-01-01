---
name: scene-choreography
description: Plan readable object and character gestures within original animated shots using bounded frame timing, labeled actions, and smooth progress. Use for story-driven animation planning and review before rendering, not as proof of finished motion.
---
# Scene choreography

Choose a meaningful action for each shot: reach, lift, look, release, pour, react, or another event that reveals new information. It must affect the scene; moving a camera over an unchanged picture does not count.

Use `python scripts/plan_motion.py --frames 96 --fps 24` to generate an editable normalized timing model. It gives anticipation, purposeful action, and settling phases; remap progress to the object's actual coordinates or joint rotations in the animation engine. Anchor hands to contacted props when the story calls for a grip or release. Keep dynamic objects visually separate from camera movement.

The helper does not produce art, render video, validate anatomy, or guarantee good animation. Render a brief action test first, inspect actual beginning/contact/end poses and silhouette, and revise any implausible contacts or occlusions. Then render the complete shot, check the actual file, and use the visual changes to support the story.
