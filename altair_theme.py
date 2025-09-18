import altair as alt


@alt.theme.register("largefont", enable=True)
def largefont():
    return {
        "config": {
            "axisX": {"grid": False},
            "axisY": {"grid": False},
            "view": {"stroke": None},
            "title": {"fontSize": 18},
            "axis": {
                "labelFontSize": 18,
                "titleFontSize": 18,
            },
            "header": {
                "labelFontSize": 18,
                "titleFontSize": 18,
                "labelFontWeight": "bold",
                "titleFontWeight": "bold",
            },
            "legend": {
                "labelFontSize": 18,
                "titleFontSize": 18,
            },
            "mark": {
                "fontSize": 18,
            },
            "boxplot": {"box": {"stroke": "black"}},
        }
    }


greyrange = ["lightgrey", "darkgrey"]

scatter_args = {"stroke": "black", "strokeOpacity": 0.3, "fillOpacity": 0}
