package ma.hbpremium.pointage.data.api

import kotlinx.coroutines.CancellationException
import kotlinx.serialization.json.Json
import retrofit2.HttpException
import java.io.IOException

/** Failure of an API call, reduced to what the UI needs to show. */
sealed interface ApiFailure {
    /** The server answered with an RFC 7807 problem (e.g. INVALID_CREDENTIALS). */
    data class Http(
        val status: Int,
        val code: String,
        val title: String,
    ) : ApiFailure

    /** No response: offline, timeout, DNS… The punch then goes to the offline queue. */
    data object Network : ApiFailure

    data class Unexpected(
        val message: String,
    ) : ApiFailure
}

class ApiException(
    val failure: ApiFailure,
) : Exception(failure.toString())

/** Worth retrying later: no response, or a server-side error. */
val ApiFailure.isRetryable: Boolean
    get() = this is ApiFailure.Network || (this is ApiFailure.Http && status >= 500)

private val problemJson = Json { ignoreUnknownKeys = true }

/** Runs an API call and converts transport/HTTP errors into [ApiException]. */
suspend fun <T> apiCall(block: suspend () -> T): T =
    try {
        block()
    } catch (e: CancellationException) {
        throw e
    } catch (e: HttpException) {
        val body = e.response()?.errorBody()?.string()
        val problem = body?.let { runCatching { problemJson.decodeFromString<Problem>(it) }.getOrNull() }
        throw ApiException(
            ApiFailure.Http(e.code(), problem?.code ?: "HTTP_${e.code()}", problem?.title ?: e.message()),
        )
    } catch (e: IOException) {
        throw ApiException(ApiFailure.Network)
    } catch (e: ApiException) {
        throw e
    } catch (e: Exception) {
        throw ApiException(ApiFailure.Unexpected(e.message ?: e.javaClass.simpleName))
    }
