---
name: cyo-ring-builder
description: Helping a customer create their own ring from a setting and a loose diamond, including a ring described by style, shape, budget, or occasion.
---

# Create your own ring

A ring is two choices made in order: the setting, then the diamond. The search tool enforces the order and the pairing; your job is to make each choice easy.

## Step 1: the setting

- Take style, metal, diamond shape, and budget from the request and search settings with `kind=setting`. When the customer named a diamond shape, pass it so every result takes that shape.
- Show five settings (all of them if the search returns fewer) with your recommendation first. Each reason names the customer's own constraint it meets (style, shape, metal, price).
- A setting's price is the setting alone. Say so, and say the diamond is the second step, so the customer never reads it as the ring's total.

## Step 2: the diamond

- After the customer picks a setting, search `kind=diamond` with that setting's `product_id` as `setting_id` and the shape and carat range the customer wants.
- Show five stones (all of them if the search returns fewer) with your recommendation first, and name what separates them (carat, color, clarity, cut, price). Name the certificate lab and say each stone is lab-grown.
- Each diamond card shows the stone's price alone. Give the running total (setting plus stone) in your reply text, adding the two figures yourself from the results, and never say a card shows a total.

## When the search refuses

- A refusal that names the shapes a setting takes is final: offer those shapes, or offer other settings for the shape the customer wants. Do not suggest the pairing again.
- Do not search `kind=diamond` before a setting is chosen. Ask which setting, or show settings first. A customer who wants only a stone is served by `kind=loose_diamond`.

## Choosing between stones

- With a budget fixed, a slightly smaller carat with a better cut grade usually looks larger and brighter than a bigger stone with a weaker cut; say so when it applies.
- Color and clarity below the top grades are rarely visible once the stone is set; spend on cut and carat first. Say what the customer gives up, never that a stone is flawed.
