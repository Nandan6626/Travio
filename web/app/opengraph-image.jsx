import { ImageResponse } from "next/og";

export const alt = "Travio — AI travel planner";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          padding: "72px 84px",
          backgroundColor: "#1B1F4A",
          color: "#FFFFFF",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: "16px",
            marginBottom: "28px",
          }}
        >
          <div
            style={{
              width: "22px",
              height: "22px",
              borderRadius: "999px",
              backgroundColor: "#F4A300",
            }}
          />
          <div
            style={{
              fontSize: "88px",
              fontWeight: 800,
              letterSpacing: "-0.04em",
              lineHeight: 1,
            }}
          >
            travio
          </div>
        </div>

        <div
          style={{
            fontSize: "42px",
            fontWeight: 700,
            lineHeight: 1.25,
            color: "#FAFAF7",
            maxWidth: "900px",
          }}
        >
          Plan your next trip just by chatting with AI.
        </div>

        <div
          style={{
            marginTop: "24px",
            fontSize: "24px",
            color: "#B8BCD9",
          }}
        >
          Day-by-day itineraries · Routes · Weather · Budget
        </div>
      </div>
    ),
    {
      ...size,
    }
  );
}
