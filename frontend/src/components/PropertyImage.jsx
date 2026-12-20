import { useEffect, useState } from 'react';
import { propertyImagePaths } from './propertyImages';

export default function PropertyImage({
  src,
  alt,
  className = 'prop-img',
  fallbackSrc = propertyImagePaths.apartment,
  ...props
}) {
  const [imageSrc, setImageSrc] = useState(src || fallbackSrc);

  useEffect(() => {
    setImageSrc(src || fallbackSrc);
  }, [src, fallbackSrc]);

  const handleError = (event) => {
    if (imageSrc !== fallbackSrc) {
      setImageSrc(fallbackSrc);
      return;
    }
    event.currentTarget.onerror = null;
  };

  return (
    <img
      {...props}
      src={imageSrc}
      alt={alt}
      className={className}
      loading="lazy"
      onError={handleError}
    />
  );
}
