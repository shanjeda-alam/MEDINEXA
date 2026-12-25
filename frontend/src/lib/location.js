/** Asks the device for its position, only after a press. Rejects with a message that says what to do instead. */
export function askLocation() {
  return new Promise((resolve, reject) => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      reject(new Error("This device or browser cannot share its location. Please choose your district instead."));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => resolve({ latitude: Number(coords.latitude.toFixed(5)), longitude: Number(coords.longitude.toFixed(5)), accuracy: Math.round(coords.accuracy) }),
      (err) => reject(new Error(err.code === 1
        ? "You did not allow the location. Please choose your district instead, or allow it in your browser settings."
        : "Your location could not be found. Please choose your district instead, or try again outdoors.")),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 },
    );
  });
}

export const mapLink = ({ latitude, longitude }) => `https://www.google.com/maps/search/?api=1&query=${latitude},${longitude}`;
export const directionsLink = ({ latitude, longitude }) => `https://www.google.com/maps/dir/?api=1&destination=${latitude},${longitude}`;
