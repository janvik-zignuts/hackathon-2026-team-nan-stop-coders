import { useMutation } from '@tanstack/react-query';

import { downloadInvoicePdf } from '../../pdf/downloadInvoicePdf';

/** Made in the browser from the invoice that is on the screen. */
export const useDownloadOwnInvoice = () => useMutation({ mutationFn: downloadInvoicePdf });
