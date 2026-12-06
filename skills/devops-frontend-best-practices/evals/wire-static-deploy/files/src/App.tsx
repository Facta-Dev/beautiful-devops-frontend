type Props = {
  apiBaseUrl: string;
  realtimeUrl: string;
};

export function App({ apiBaseUrl, realtimeUrl }: Props) {
  return (
    <main>
      <h1>Heimdall</h1>
      <p>API: {apiBaseUrl}</p>
      <p>Realtime: {realtimeUrl}</p>
    </main>
  );
}
