const express = require("express");
const cookieParser = require("cookie-parser");
const { requestId } = require("./middleware/request-id");
const { requireJsonBody } = require("./middleware/content-type");
const { checkOrigin } = require("./middleware/origin");
const { noStore } = require("./middleware/no-store");
const { loadSession } = require("./middleware/session");
const { errorHandler, notFoundHandler } = require("./errors");

const app = express();
app.disable("x-powered-by");
app.set("etag", false);

app.use(express.json({ limit: "1mb" }));
app.use(requestId);
app.use(requireJsonBody);
app.use(cookieParser());
app.use(checkOrigin);
app.use(noStore);
app.use(loadSession);

app.use(require("./routes/sessions"));
app.use(require("./routes/products"));
app.use(require("./routes/warehouses"));
app.use(require("./routes/transfers"));
app.use(require("./routes/alerts"));

app.use(notFoundHandler);
app.use(errorHandler);

module.exports = app;
