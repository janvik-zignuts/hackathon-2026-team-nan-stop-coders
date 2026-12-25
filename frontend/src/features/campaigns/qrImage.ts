const QR_SIZE = 1024;

/** The QR code as the address of an image. In an image nothing in it can run, unlike as HTML in the page. */
export function toQrImage(svg: string): string {
  // The API sends the short form for inside a page. As an image it needs its namespace and a size.
  const complete = svg.replace(
    /<svg\b/,
    `<svg xmlns="http://www.w3.org/2000/svg" width="${QR_SIZE}" height="${QR_SIZE}"`,
  );
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(complete)}`;
}

/** Saves the QR code as a PNG, which opens and prints everywhere. */
export async function downloadQr(source: string, fileName: string): Promise<void> {
  const image = new Image();
  image.src = source;
  await image.decode();

  const canvas = document.createElement('canvas');
  canvas.width = QR_SIZE;
  canvas.height = QR_SIZE;
  const context = canvas.getContext('2d');
  if (!context) throw new Error('No canvas');
  context.fillStyle = 'white'; // a see-through code cannot be scanned from a dark poster
  context.fillRect(0, 0, QR_SIZE, QR_SIZE);
  context.imageSmoothingEnabled = false;
  context.drawImage(image, 0, 0, QR_SIZE, QR_SIZE);

  const file = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/png'));
  if (!file) throw new Error('No image');
  const address = URL.createObjectURL(file);
  const link = document.createElement('a');
  link.href = address;
  link.download = fileName;
  link.click();
  setTimeout(() => URL.revokeObjectURL(address), 1000);
}
