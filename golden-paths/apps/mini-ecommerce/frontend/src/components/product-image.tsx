import { useState } from "react";

import type { Product } from "../api/contract";
import { staticProductImagePath } from "../lib/product-image";

export function ProductImage({ product }: { product: Product }) {
  const src = staticProductImagePath(product.image_url);
  const [failedSrc, setFailedSrc] = useState<string | null>(null);

  if (src && src !== failedSrc) {
    return (
      <img
        className="product-image"
        data-testid="product-image"
        src={src}
        alt={product.name}
        onError={() => setFailedSrc(src)}
      />
    );
  }
  return (
    <div className="product-image product-image--placeholder" role="img" aria-label={product.name}>
      {src ? "Image unavailable" : "No image"}
    </div>
  );
}
