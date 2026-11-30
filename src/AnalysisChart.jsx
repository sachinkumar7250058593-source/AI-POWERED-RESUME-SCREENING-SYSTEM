import {
  Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";

export default function AnalysisChart({ data }) {
  return (
    <ResponsiveContainer width="100%" height={178}>
      <BarChart data={data} layout="vertical" margin={{ left: 4, right: 12, top: 4, bottom: 4 }} barSize={13}>
        <CartesianGrid stroke="#eef1ef" horizontal={false} />
        <XAxis type="number" domain={[0, 100]} tick={{ fill: "#87918c", fontSize: 10 }} tickLine={false} axisLine={false} />
        <YAxis type="category" dataKey="name" width={76} tick={{ fill: "#59645e", fontSize: 11 }} tickLine={false} axisLine={false} />
        <Tooltip cursor={{ fill: "#f6f8f7" }} formatter={(value) => [`${value}%`, "Relevance"]} />
        <Bar dataKey="score" radius={[0, 5, 5, 0]}>
          {data.map((_, index) => <Cell key={index} fill={["#248d7b", "#86b9aa", "#649ac4", "#c5d5cd"][index % 4]} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
