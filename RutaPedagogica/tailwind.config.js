/** @type {import('tailwindcss').Config} */
module.exports = {
    content: [
        "./home/templates/**/*.html",
        "./mysite/templates/**/*.html",
        "./home/static/js/**/*.js",
        "./mysite/static/js/**/*.js",
    ],
    theme: {
        extend: {
            colors: {
                cream: "#fdf6e3",
                ink: "#1a1a1a",
                tdf: {
                    cream: "#FDF6E3",
                    dark: "#1A1A1A",
                    bio: "#38A169",
                    bioLight: "#E6F4EA",
                    data: "#0056B3",
                    dataLight: "#E8F1FA",
                    game: "#E53E3E",
                    gameLight: "#FDE8E8",
                },
            },
            fontFamily: {
                sans: ["Inter", "system-ui", "sans-serif"],
                display: ["Plus Jakarta Sans", "system-ui", "sans-serif"],
            },
        },
    },
    plugins: [],
};
