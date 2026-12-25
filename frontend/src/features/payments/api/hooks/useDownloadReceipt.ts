import { useMutation } from '@tanstack/react-query';

import { downloadReceiptPdf } from '../../pdf/downloadReceiptPdf';

/** Made in the browser from the payment itself: the API has no receipt. */
export const useDownloadReceipt = () => useMutation({ mutationFn: downloadReceiptPdf });
