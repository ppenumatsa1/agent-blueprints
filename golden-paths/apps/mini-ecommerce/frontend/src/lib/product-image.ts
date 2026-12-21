// Product images are synthetic SVGs bundled with the SPA (public/products) and served by the
// frontend origin. The API returns only their path, so no credential is ever sent for an image.
const STATIC_IMAGE_PATH = /^\/products\/[a-z0-9][a-z0-9-]*\.svg$/;

/** The path to render for an API `image_url`, or null when it is not a bundled static image. */
export function staticProductImagePath(imageUrl: string | null | undefined): string | null {
  return imageUrl && STATIC_IMAGE_PATH.test(imageUrl) ? imageUrl : null;
}
