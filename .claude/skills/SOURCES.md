# Third-party skills

Copied unmodified from these commits, except where noted below.

| Skill | Source | Commit |
|---|---|---|
| humanizer | https://github.com/blader/humanizer | 772ddef05eaca885ea74a24eb3ff56c96a200a3b |
| grill-me | https://github.com/mattpocock/skills | 688f28b1fffc493a91d0d92f4a41ec1a8a853194 |
| grilling | https://github.com/mattpocock/skills | 688f28b1fffc493a91d0d92f4a41ec1a8a853194 |
| seo-audit | https://github.com/coreyhaines31/marketingskills | 52e78c716af775e50b80f72025413872aa0b09b5 |
| ai-seo | https://github.com/coreyhaines31/marketingskills | 52e78c716af775e50b80f72025413872aa0b09b5 |
| content-strategy | https://github.com/coreyhaines31/marketingskills | 52e78c716af775e50b80f72025413872aa0b09b5 |
| pricing | https://github.com/coreyhaines31/marketingskills | 52e78c716af775e50b80f72025413872aa0b09b5 |
| canvas-design | https://github.com/anthropics/skills | 719bc4d770751e89b8937629f83a2f87bcdef070 |
| hallmark | https://github.com/nutlope/hallmark | 04977e15f3dfd6ee4b74c887dac3eb52665d6c92 |
| web-design-guidelines | https://github.com/vercel-labs/agent-skills | 18e8440f8e9eebe072fe1617bf19af957e942a97 |
| etsy-seo | https://github.com/nexscope-ai/eCommerce-Skills | 55c38c0fcc487d68041199cbd6a6c70fdd3d1f8a |

`etsy-seo` is modified: upstream's analyzer ignored its input and always scored a
demo bracelet. It now reads the listing JSON, accepts `keywords`, prints all
findings, and prefers titles of 15 words or fewer. SKILL.md was updated to match.
