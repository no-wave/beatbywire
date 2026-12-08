---
title: "MuJoCo Has No Static Friction"
description: "Push with just 20% of the friction limit and the object still creeps"
date: 2026-11-20
categories: [sim2real, mujoco]
---

I confirmed this while writing Chapter 2 of the Sim2Real book: MuJoCo's contact model has no static friction.

| Applied force (relative to friction limit) | Distance moved in 5 s |
|---|---|
| 20% | 3.06 mm |
| 80% | 42.4 mm |

In the real world both should be zero. If holding an object still, or inserting a part and letting go, quietly falls apart in simulation, this is the first thing to suspect.

The full experiment is in [Chapter 2 What the Engine Approximates](../../../../books/sim2real/ch02.html) (Korean).
