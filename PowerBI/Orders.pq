let
    Download = Web.Contents("https://raw.githubusercontent.com/yknkv0468-lgtm/E-Commerce-analytics-and-intelligence-platform/main/data/orders.csv"),
    Csv = Csv.Document(Download, [Delimiter=",", Columns=6, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Csv, [PromoteAllScalars=true]),
    Missing = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, {"late","rating"}),
    Typed = Table.TransformColumnTypes(Missing,{{"purchased", type date},{"customer", Int64.Type},{"region", type text},{"goods", Currency.Type},{"late", Int64.Type},{"rating", type number}}, "en-US"),
    Month = Table.AddColumn(Typed, "Month", each Date.ToText([purchased], "yyyy-MM"), type text),
    Year = Table.AddColumn(Month, "Year", each Date.ToText([purchased], "yyyy"), type text),
    Service = Table.AddColumn(Year, "Service", each if [late]=null then "Unknown" else if [late]=1 then "Late" else "On time", type text)
in
    Service
