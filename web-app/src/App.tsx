const labels = {
  vi: {
    title: "HustNav Web",
    subtitle: "Bản dựng khởi tạo cho giao diện công khai",
    status: "Sẵn sàng kết nối API đọc",
  },
  en: {
    title: "HustNav Web",
    subtitle: "Bootstrap build for the public web client",
    status: "Ready to integrate read-only API",
  },
} as const;

export function App() {
  return (
    <main style={{ fontFamily: "sans-serif", padding: "2rem", lineHeight: 1.4 }}>
      <h1>{labels.vi.title}</h1>
      <p>{labels.vi.subtitle}</p>
      <p>{labels.en.subtitle}</p>
      <small>{labels.vi.status}</small>
    </main>
  );
}
