export const propertyImagePaths = {
  villa: '/images/properties/luxury-villa.jpg',
  apartment: '/images/properties/apartment-building.jpg',
  livingRoom: '/images/properties/living-room.jpg',
  kitchen: '/images/properties/modern-kitchen.jpg',
  bedroom: '/images/properties/modern-bedroom.jpg',
  office: '/images/properties/commercial-office.jpg',
};

export function getPropertyImage(property) {
  const apiImages = Array.isArray(property?.images)
    ? property.images.filter((image) => typeof image?.image_url === 'string' && image.image_url)
    : [];
  const seededExterior = apiImages.find((image) =>
    /\/PLACEZA_Property_Images\/property-\d{2}\/exterior\.jpg$/.test(image.image_url)
  );
  const primaryImage = apiImages.find((image) => image.is_primary);
  if (seededExterior || primaryImage || apiImages.length > 0) {
    return (seededExterior || primaryImage || apiImages[0]).image_url;
  }

  const type = (property?.property_type || '').toLowerCase();

  if (type === 'villa' || type === 'independent_house') {
    return propertyImagePaths.villa;
  }
  if (type === 'commercial_office') {
    return propertyImagePaths.office;
  }
  if (type === 'commercial_retail') {
    return propertyImagePaths.apartment;
  }

  const apartmentImages = [
    propertyImagePaths.apartment,
    propertyImagePaths.livingRoom,
    propertyImagePaths.bedroom,
  ];
  const propertyId = Number(property?.id);
  return apartmentImages[
    Number.isFinite(propertyId) && propertyId > 0 ? (propertyId - 1) % apartmentImages.length : 0
  ];
}

export function getPropertyGallery(property) {
  const primary = getPropertyImage(property);
  const apiImages = Array.isArray(property?.images)
    ? property.images.filter((image) => typeof image?.image_url === 'string' && image.image_url)
    : [];
  if (apiImages.length > 0) {
    return [...new Set(apiImages.map((image) => image.image_url).filter((url) => url !== primary))];
  }

  const commonImages =
    (property?.property_type || '').toLowerCase() === 'commercial_office'
      ? [propertyImagePaths.office]
      : [primary, propertyImagePaths.livingRoom, propertyImagePaths.kitchen, propertyImagePaths.bedroom];

  return [...new Set(commonImages.filter((imageUrl) => imageUrl !== primary))];
}

export function getPropertyImageAlt(property, view) {
  const description = view ? `${property?.title || 'Property'} - ${view}` : property?.title || 'Property';
  return property?.is_sample_data
    ? `${description} - AI-generated illustrative image, not an actual property photo`
    : description;
}
