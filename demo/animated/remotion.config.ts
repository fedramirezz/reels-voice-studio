import { Config } from "@remotion/cli/config";

// three.js needs WebGL: "angle" uses the GPU where there is one; CI / cloud containers can pass --gl=swangle.
Config.setChromiumOpenGlRenderer("angle");
Config.setVideoImageFormat("jpeg");
Config.setJpegQuality(95);
