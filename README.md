# Parkour film in three pipelines

One 18.5-second film, drawn in three ways: C++ on the CPU, WebGPU in the browser, and Blender Cycles.

## Side-by-side video

<!-- player -->
[Play the side-by-side video](https://az9713.github.io/parkour-three-renders/work/side-by-side.mp4)
<!-- /player -->

**Full quality:** [side-by-side.mp4](https://az9713.github.io/parkour-three-renders/work/side-by-side.mp4) (2880 × 1200, 554 frames, 22 MB, no sound).

**Live web pages:** [this page with the full-quality video](https://az9713.github.io/parkour-three-renders/README.html) and the [interactive WebGPU website](https://az9713.github.io/parkour-three-renders/web/index.html).

All six films show the same frame at the same time. The top row is the colour film. The bottom row is the breakdown film, which shows the performer and the sets as clay, wire, and line drawings.

| Pipeline | Colour | Breakdown |
|---|---|---|
| C++ on the CPU | [film](https://az9713.github.io/parkour-three-renders/work/parkour-cpp-colour.mp4) | [film](https://az9713.github.io/parkour-three-renders/work/parkour-cpp-breakdown.mp4) |
| WebGPU, Three.js | [film](https://az9713.github.io/parkour-three-renders/work/parkour-webgpu-colour.mp4) | [film](https://az9713.github.io/parkour-three-renders/work/parkour-webgpu-breakdown.mp4) |
| Blender Cycles | [film](https://az9713.github.io/parkour-three-renders/work/parkour-blender-colour.mp4) | [film](https://az9713.github.io/parkour-three-renders/work/parkour-blender-breakdown.mp4) |

## Who made what

- **Peter Gostev** wrote the C++ renderer: [petergpt/cpp-3d-styles](https://github.com/petergpt/cpp-3d-styles). We compiled it and ran it.
- **Claude, directed by az9713,** made the scene export, the WebGPU renderer, the website, and the Blender renderer.
- **The WebGPU and Blender films are not fully independent.** In 196 of 554 frames (atrium and stage), the background is a C++ picture. The other 358 frames are new renders that use shapes, motion, and painted colours from the C++ project.

## The role of Google Colab

Google Colab lends you a computer with a graphics processor (GPU) through a web page. **We used it only to finish the Blender films.** It made no part of the C++ films, the WebGPU films, or the website.

| Blender frames | Computer |
|---|---|
| Colour 0–439 (440 frames) | Our PC, RTX 3050 |
| Colour 440–553 (114 frames) | Colab, Tesla T4 |
| Breakdown, 285 new frames | Colab, Tesla T4 |

The other 269 breakdown frames are copies of Blender colour frames.

### Why we used Colab

1. At 18:14 on 2026-12-13, the PC was very low on memory. Claude Code stopped the Blender render after 440 colour frames.
2. 399 frames remained. The estimate for the PC was about 2 hours or more, with the risk of a second stop.
3. The user asked Claude to finish on Colab.

Colab was not the only way. The render can continue after a stop, so the PC could also finish it later. Colab removed the load from the PC.

### How Claude talked to Colab

Claude runs on the PC and has no direct line to the Colab computer. It used a notebook page in the user's Chrome browser, where the user was already signed in.

```text
Claude Code on the PC
   |  clicks, types, uploads, takes screenshots
   v
Chrome, with the Claude extension
   |  Colab notebook page
   v
Colab computer (Tesla T4): builds the scene, runs Blender
   |  browser download
   v
Downloads folder on the PC --> work/blender/ --> finished films
```

- **Commands:** Claude typed Linux commands into a notebook cell and ran the cell.
- **Answers:** Claude read the text below the cell from screenshots.
- **Files to Colab:** Claude uploaded one file through the Files panel of the page.
- **Files from Colab:** a command in the cell started a normal browser download.

Claude also tried a second connection, the `colab-mcp` tool. It can add and run notebook cells without clicks. But it was connected to a different Colab session without a GPU, so it did not do the render.

### How Colab completed the task

1. **Check the account.** The plan had sufficient compute units. Claude selected an L4 GPU, but Colab supplied a T4.
2. **Send a small kit, not the data.** The scene data was about 13 GB, and the upload speed was about 0.6 MB/s. That is about 6 hours. Claude sent a 54 KB kit with scripts and two small data files.
3. **Build the scene on Colab.** The script downloaded Gostev's public source and compiled the exporters. It then made the scene data again.
4. **Compare the data.** 10 of 10 checked files were identical to the files on the PC.
5. **Compare a picture.** Both computers drew frame 439. The average difference was 0.11 on a scale of 0 to 255.
6. **Render.** Two Blender processes shared the GPU: one for colour, one for breakdown. When colour was complete, Claude started a second process for the last breakdown frames.
7. **Download and join.** Claude downloaded the frames, counted them, and made the two films on the PC.
8. **Close Colab.** Claude ended both Colab sessions. The work used 3.66 compute units.

The user asked for Colab at 20:09. All frames were on the PC at about 21:56.

### What went wrong on Colab

- **Wrong Blender version:** Claude installed 5.2.1, but the PC used 5.3.0. A version check on the PC had failed with `blender: command not found`, and Claude did not follow it up. The comparisons showed only small differences, so the frames were not rendered again.
- **Lost connection:** the Chrome connection stopped for a short time. The page then opened the session without a GPU, and one command ran there. No frame was affected.
- **Temporary computer:** Colab deletes its files when a session ends. The frames were safe only after the download.

The scripts are `scripts/colab-setup.sh` and `scripts/colab-render.sh`. They were changed to Blender 5.3.0 after the render and have not been run since.

## More information

- [DEVELOPMENT-JOURNEY.md](DEVELOPMENT-JOURNEY.md): the full story of each pipeline, with problems and measurements.
- **Interactive website:** open [the live website](https://az9713.github.io/parkour-three-renders/web/index.html) in a browser with WebGPU, for example Chrome. A full play downloads about 0.7 GB, so it can be slow. It needs a graphics processor.
- **Website on your own PC:** the data in `web/data/` is not in this branch. Make it with the export scripts and `scripts/pack.py`. Then run `python scripts/serve.py` and open `http://localhost:8123/`.
- **Make the public site again:** run `python scripts/build-site.py`. It writes the content of the `gh-pages` branch to `work/site/`.
- **Make the side-by-side video again:** run `python scripts/side-by-side.py`.

## Licence and notices

- The C++ renderer, its rendered pictures, and the scene data that we made from it come from [petergpt/cpp-3d-styles](https://github.com/petergpt/cpp-3d-styles). They have the MIT licence: see [LICENSE-cpp-3d-styles.txt](LICENSE-cpp-3d-styles.txt). Three.js in `web/vendor/` also has the MIT licence.
- **This is an independent study. It has no connection with Apple, and Apple did not approve it.** The film is a computer-drawn study of a scene from Apple's WWDC24 keynote. It shows a likeness of Craig Federighi and the macOS wordmark. The MIT licence gives no rights to the likeness or to Apple's trademarks.
- No Apple footage or audio is in this repository.
