import type { MetadataRoute } from "next";

/** Web app manifest (phone home-screen shortcut): the EdgeFront mark on a teal tile. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "EdgeFront",
    short_name: "EdgeFront",
    description: "Observed weather at the U.S. settlement stations, with source and time stamp.",
    start_url: "/",
    display: "browser",
    background_color: "#F4F5F2",
    theme_color: "#0A6E69",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
