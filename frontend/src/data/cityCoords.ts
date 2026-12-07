/*
  Where each city sits on the map: latitude, longitude and its state.
  State names match the names in indiaStates.json.

  Venues now carry their own latitude and longitude, looked up from the address when
  a host adds them, and the map uses those. This table is only the fallback for a
  city whose venues have no position yet.
*/
export interface CityCoord {
  lat: number;
  lon: number;
  state: string;
}

export const CITY_COORDS: Record<string, CityCoord> = {
  Ahmedabad: { lat: 23.0225, lon: 72.5714, state: "Gujarat" },
  Bengaluru: { lat: 12.9716, lon: 77.5946, state: "Karnataka" },
  Bhopal: { lat: 23.2599, lon: 77.4126, state: "Madhya Pradesh" },
  Bhubaneswar: { lat: 20.2961, lon: 85.8245, state: "Odisha" },
  Chandigarh: { lat: 30.7333, lon: 76.7794, state: "Chandigarh" },
  Chennai: { lat: 13.0827, lon: 80.2707, state: "Tamil Nadu" },
  Coimbatore: { lat: 11.0168, lon: 76.9558, state: "Tamil Nadu" },
  Delhi: { lat: 28.6139, lon: 77.209, state: "Delhi" },
  Erode: { lat: 11.341, lon: 77.7172, state: "Tamil Nadu" },
  Guwahati: { lat: 26.1445, lon: 91.7362, state: "Assam" },
  Hyderabad: { lat: 17.385, lon: 78.4867, state: "Telangana" },
  Indore: { lat: 22.7196, lon: 75.8577, state: "Madhya Pradesh" },
  Jaipur: { lat: 26.9124, lon: 75.7873, state: "Rajasthan" },
  Kochi: { lat: 9.9312, lon: 76.2673, state: "Kerala" },
  Kolkata: { lat: 22.5726, lon: 88.3639, state: "West Bengal" },
  Lucknow: { lat: 26.8467, lon: 80.9462, state: "Uttar Pradesh" },
  Madurai: { lat: 9.9252, lon: 78.1198, state: "Tamil Nadu" },
  Mangaluru: { lat: 12.9141, lon: 74.856, state: "Karnataka" },
  Mumbai: { lat: 19.076, lon: 72.8777, state: "Maharashtra" },
  Mysuru: { lat: 12.2958, lon: 76.6394, state: "Karnataka" },
  Nagpur: { lat: 21.1458, lon: 79.0882, state: "Maharashtra" },
  Panaji: { lat: 15.4909, lon: 73.8278, state: "Goa" },
  Patna: { lat: 25.5941, lon: 85.1376, state: "Bihar" },
  Pune: { lat: 18.5204, lon: 73.8567, state: "Maharashtra" },
  Thiruvananthapuram: { lat: 8.5241, lon: 76.9366, state: "Kerala" },
  Tiruchirappalli: { lat: 10.7905, lon: 78.7047, state: "Tamil Nadu" },
  Vijayawada: { lat: 16.5062, lon: 80.648, state: "Andhra Pradesh" },
  Visakhapatnam: { lat: 17.6868, lon: 83.2185, state: "Andhra Pradesh" },
};

// Places that share a dot with a bigger neighbour, and other spellings of a city name.
const SAME_DOT: Record<string, string> = {
  "Navi Mumbai": "Mumbai",
  "New Delhi": "Delhi",
  Noida: "Delhi",
  Gurugram: "Delhi",
  Bangalore: "Bengaluru",
  Mysore: "Mysuru",
  Cochin: "Kochi",
  Trivandrum: "Thiruvananthapuram",
};

/** The dot a city belongs to, or null when the city is not on the map. */
export function mapCity(city: string | undefined): string | null {
  if (!city) return null;
  const name = SAME_DOT[city.trim()] ?? city.trim();
  return name in CITY_COORDS ? name : null;
}
