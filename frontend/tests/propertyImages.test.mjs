import assert from 'node:assert/strict';
import { access, readFile } from 'node:fs/promises';
import test from 'node:test';
import {
  getPropertyGallery,
  getPropertyImage,
  getPropertyImageAlt,
  propertyImagePaths,
} from '../src/components/propertyImages.js';

const assetsRoot = new URL(
  '../public/images/properties/PLACEZA_Property_Images/',
  import.meta.url
);
const manifest = JSON.parse(
  await readFile(new URL('manifest.json', assetsRoot), 'utf8')
);

test('all twenty stable property folders map to three present illustrative images', async () => {
  assert.equal(manifest.length, 60);
  const entriesByProperty = new Map();

  for (const entry of manifest) {
    assert.equal(entry.actual_property_photo, false);
    const entries = entriesByProperty.get(entry.property_id) || [];
    entries.push(entry);
    entriesByProperty.set(entry.property_id, entries);
    await access(new URL(entry.file, assetsRoot));
  }

  assert.equal(entriesByProperty.size, 20);
  for (let index = 1; index <= 20; index += 1) {
    const seedKey = `property-${String(index).padStart(2, '0')}`;
    const entries = entriesByProperty.get(seedKey);
    assert.deepEqual(
      entries.map((entry) => entry.image_type).sort(),
      ['exterior', 'gallery', 'interior']
    );
    assert.ok(entries.every((entry) => entry.file.startsWith(`${seedKey}/`)));
  }
});

test('database images drive the same primary and gallery across property views', () => {
  const property = {
    id: 501,
    title: 'Fictional demo apartment',
    is_sample_data: true,
    property_type: 'residential_apartment',
    images: [
      {
        image_url: '/images/properties/PLACEZA_Property_Images/property-09/interior.jpg',
        is_primary: false,
      },
      {
        image_url: '/images/properties/PLACEZA_Property_Images/property-09/exterior.jpg',
        is_primary: true,
      },
      {
        image_url: '/images/properties/PLACEZA_Property_Images/property-09/gallery.jpg',
        is_primary: false,
      },
    ],
  };

  assert.equal(
    getPropertyImage(property),
    '/images/properties/PLACEZA_Property_Images/property-09/exterior.jpg'
  );
  assert.deepEqual(getPropertyGallery(property), [
    '/images/properties/PLACEZA_Property_Images/property-09/interior.jpg',
    '/images/properties/PLACEZA_Property_Images/property-09/gallery.jpg',
  ]);
  assert.match(getPropertyImageAlt(property), /AI-generated illustrative image/);
});

test('existing fallback image mappings remain available when API images are absent', () => {
  assert.equal(
    getPropertyImage({ id: 1, property_type: 'villa' }),
    propertyImagePaths.villa
  );
  assert.deepEqual(getPropertyGallery({ id: 1, property_type: 'villa' }), [
    propertyImagePaths.livingRoom,
    propertyImagePaths.kitchen,
    propertyImagePaths.bedroom,
  ]);
});
