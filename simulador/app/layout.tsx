import type { Metadata } from 'next';
import { Geist, Geist_Mono } from 'next/font/google';
import './globals.css';

const geistSans = Geist({
  variable: '--font-geist-sans',
  subsets: ['latin'],
});

const geistMono = Geist_Mono({
  variable: '--font-geist-mono',
  subsets: ['latin'],
});

export const metadata: Metadata = {
  metadataBase: new URL('http://localhost:3000'),
  title: 'Vortex TCS Lab — Traction Control HIL',
  description: 'Simulador veicular e console de telemetria CAN para a ECU de controle de tração STM32.',
  openGraph: {
    title: 'Vortex TCS Lab',
    description: 'Traction Control · HIL · CAN J1939',
    images: [{ url: '/og.png', width: 1536, height: 864, alt: 'Vortex TCS Lab telemetry console' }],
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Vortex TCS Lab',
    description: 'Traction Control · HIL · CAN J1939',
    images: ['/og.png'],
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="pt-BR" className="dark">
      <body
        className={`${geistSans.variable} ${geistMono.variable} antialiased`}
      >
        {children}
      </body>
    </html>
  );
}
