# Gus

Gus is an auto gain for the Behringer WING. He listens to your inputs through the WING's meters while someone plays, sings or talks, sets each preamp to a good level, and tells you out loud what he changed.

The WING doesn't have auto gain built in. Gus does it from a Mac on the same network.

It works with VoiceOver from the ground up, and it looks good too.

## What's here

- `wing_autogain.py`: the command-line tool, `wing-autogain`. Python 3, no extra packages.
- `GusApp/`: a native Mac app (SwiftUI) on top of it.
- `test_wing_autogain.py`: tests, run against a built-in pretend WING.

## What Gus does

- Sets gain for everything, one DCA, one channel or one input.
- Listens for 8 seconds, moves gain in small steps, then listens again to check.
- Speaks each result as it goes. In the app, through VoiceOver if it's running.
- Practice mode, with a pretend WING, so you can try it with no console. The pretend WING can play real recordings too, with `--sim-audio "A1=kick.wav,B22=vox.wav@-30"` or `--sim-audio-dir` and a folder of files named after the channels.
- A "just tell me" mode that measures and changes nothing.
- Undo for the last run.

## Safety

- He only ever changes preamp gain. Never phantom power, never faders.
- He never raises a silent input, and always brings a clipping one down.
- Every change is logged, with the old and new value.

## How Gus was tested

Besides the tests, Gus was run over a real live multitrack: kick, two snares, three toms, hi-hat, overheads, organ, keys, guitar, vocal and backing tracks, plus bass and horn takes. The pretend WING played each track the way the real meter is expected to report it, a peak every 50 ms, with gain moving the level and clipping at full scale. Each track was started too low, about right and clipping, at 40 places in the set.

That turned up four things, now fixed:

- The "level didn't follow the gain" warning went off in up to half the runs, just because music gets louder and softer. Now it needs at least 6 dB of gain change and almost no level change, and it fires in 10 percent of runs or fewer.
- A softer bar on the check pass could make him raise, then lower again. Now each check counts everything he has heard so far.
- A snare at low gain, lots of short separate hits, was called "only a blip". Now separate hits count.
- Toms are mostly kit bleed while the band plays, and clipped in most runs. They now have their own target, minus 14, and in a whole-band run Gus suggests doing them one at a time.

The 8-second listen, the 12 dB step, the 2 dB window and the other targets held up, so they stayed. The regression tests make their own short drum, voice and keys signals, so no audio is stored here.

A second round, in December 2026, covered every kind of source: kick, snares, toms, hi-hat, overheads, bongos, congas, timbale and percussion overheads, bass DI and amp, guitar amp and DI, organ, Leslie, Rhodes, stage piano, miked piano, vocals, trumpet, alto and tenor sax, trombone, upright bass, strings, room mics and a talkback mic. That's 33 recordings, each started too low, about right and clipping at 12 places in the song, plus a vocal with hiss under it, a vocal with drum bleed, silence, and an input with nothing plugged in. It found four things, now fixed:

- An input with nothing playing but hum or hiss was raised, sometimes all the way to the top. A steady low level is now called noise: Gus leaves the gain alone and says to check the cable. No real playing in the 33 recordings was mistaken for noise.
- When a part rested right after a big raise, Gus stopped part way, often 8 dB short or more. Now he finishes from what he heard before and says to check it again.
- Pianos and Rhodes are played with touch, and their loudest notes clipped the preamp in about half the runs at the keys target. They now have their own target, minus 12. Organ, synths and other keys stay at minus 10.
- Newer versions of Python read 32-bit float WAV files, the kind REAPER renders by default, as if they were whole numbers, so the pretend WING heard them at the wrong level. Gus now converts them first.

Overall, Gus landed within 3 dB of the right gain in 78 percent of runs, up from 76.

A third round, the same day, looked at where the other 22 percent went. Most misses were a few dB low, and most of those were vocals, strings and keys. Three things changed:

- Each check pass judged on the single loudest moment of everything heard so far. Twenty four seconds of music nearly always has a louder moment than a typical eight, so every check nudged the gain down, and vocals ended 3 to 4 dB low. Now Gus takes each pass's peak and settles halfway between the loudest and their average. If the level isn't following the gain, he still goes by the loudest, so he stops raising.
- The check passes aim within 1 dB of the target instead of 2. They are judged on more listening, so they can aim closer. The first pass keeps the 2 dB window, so a source that's about right is left alone.
- A clipped meter can't say how loud the signal really is, so Gus came down a fixed amount and measured again. Now he also counts how much of the time it clipped and allows for the kind of source. A snare or conga is sharp hits, so a few clipped readings already mean it's well over. A horn, bowed strings or an organ hold their level, so they clip for a long stretch while only a little over. A clipped input still comes down at least 6 dB. If the part rests right after a capped step down, he finishes coming down instead of stopping part way, and says to check it again.

Over the same 1,224 runs, within 3 dB went from 953 (78 percent) to 998 (82 percent). Vocals went from 68 to 81 percent, horns from 77 to 82, guitars, basses and strings from 84 to 88, percussion from 75 to 79 and pianos from 67 to 72. Inputs started clipping went from 73 to 80 percent. Songs whose loudest moment would clip at the gain Gus chose went from 30 runs to 29. Started 26 dB too hot, a case outside the main set, he landed within 3 dB in 330 of 408 runs, up from 302. Two room mics now land just past the line, 3.5 dB hot, in six more runs than before. Toms stayed at 67 percent and drums at about 88.

The rest still come mostly from the music itself: a conga part that's 12 dB louder in the last chorus than in the verse, or toms that are mostly bleed. Gus sets the level for what he hears, so have each player play their loudest part while he listens.

`tools/real_eval.py` runs this test on any set of recordings: give it a list of files, the channel each one plays on, and a sensible gain for it. It never plays anything and never talks to a console.

## Status

Tested against a simulator and a fake WING built from the official WING remote protocol document. It has not been tested on a real console yet. Check the meter mapping first with `wing-autogain --probe A`.

## Install

**Mac app:** [download Gus for Mac](https://github.com/Matthew2244/gus/releases/latest/download/Gus-mac.zip), open the zip, and drag Gus into Applications. It's signed and notarized by Apple, so it opens without a warning. It's built for Apple silicon Macs.

**Command line:** [download wing-autogain](https://github.com/Matthew2244/gus/releases/latest/download/wing-autogain), put it somewhere on your PATH, and make it executable with `chmod +x wing-autogain`. It needs Python 3.

To build the app yourself instead, run `GusApp/build.sh`. It needs Xcode, and it installs Gus.app in Applications.

## License

MIT
