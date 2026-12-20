export const PREFERRED_LOCALITY_OPTIONS = [
  'Whitefield',
  'Brookefield',
  'Marathahalli',
  'Indiranagar',
  'Koramangala',
  'HSR Layout',
  'Electronic City',
  'Hebbal',
  'Jayanagar',
  'Yelahanka',
  'MG Road',
  'Bellandur',
  'Sarjapur Road',
  'JP Nagar',
  'BTM Layout',
  'Domlur',
  'Ulsoor',
  'Rajajinagar',
  'Banashankari',
  'Peenya',
];

export function togglePreferredLocality(localities, locality) {
  const selected = new Set(localities);
  if (selected.has(locality)) {
    selected.delete(locality);
  } else {
    selected.add(locality);
  }
  return PREFERRED_LOCALITY_OPTIONS.filter((option) => selected.has(option));
}
